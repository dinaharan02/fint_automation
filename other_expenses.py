import pymupdf, os, json, dotenv
from openai import OpenAI

dotenv.load_dotenv()


def openai_extraction(file_name, query_content):
    text_file = f"{file_name.split(".")[0]}.txt"
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    doc = pymupdf.open(file_name)

    with open(text_file, "w") as new_file:
        for page in doc:  # iterate the document pages
            text = page.get_text()
            new_file.write(text)

    vector_store = client.vector_stores.create(name="Financial Statements")
    file_paths = [file_name, text_file]
    file_streams = [open(path, "rb") for path in file_paths]
    file_batch = client.vector_stores.file_batches.upload_and_poll(vector_store_id=vector_store.id, files=file_streams)

    assistant = client.beta.assistants.create(name="Financial Analyst Assistant",
                                              instructions="You are an expert financial analyst. Use you knowledge base to answer questions about audited financial statements.",
                                              model="gpt-4o", tools=[{"type": "file_search"}],
                                              tool_resources={"file_search": {"vector_store_ids": [vector_store.id]}})

    message_file = client.files.create(file=open(text_file, "rb"), purpose="assistants")
    message_data = {"role": "user",
                    "content": query_content,
                    "attachments": [{"file_id": message_file.id, "tools": [{"type": "file_search"}]}]}

    thread = client.beta.threads.create(messages=[message_data])
    run = client.beta.threads.runs.create_and_poll(thread_id=thread.id, assistant_id=assistant.id)

    messages = list(client.beta.threads.messages.list(thread_id=thread.id, run_id=run.id))
    message_content = messages[0].content[0].text
    annotations = message_content.annotations
    for index, annotation in enumerate(annotations):
        message_content.value = message_content.value.replace(annotation.text, f"[{index}]")

    openai_result = message_content.value

    return openai_result


openai_extraction_result = openai_extraction("Benara bearings.pdf", """
Extract all Other Expenses - related metrics from only the Standalone Financial Statements for both financial years.

Important Note :- Strictly Avoid consolidated financial statements

Focus specifically on the "Standalone Notes to the financial statements" section that contains detailed breakdowns of "Other Expenses".

    From Profit and Loss financial statement, 
    - Other Expenses

    Read the note number of where Other Expenses
    - Note number
    Then, Look for the [Note number] in notes to financial statements.
    - List all items and amounts comes under Other Expenses note [Note number].

    If Other Expenses is 0 or not specified stop the processing.
    And consider, Other Expenses as 0.

    For each term found, provide for each financial year (e.g., 2017 and 2018):
    1. The label (as written in the document).
    2. The amounts (as written, preserving brackets or minus signs).
    Stop processing when note number identified and if next [Note number].
    3. List the items and values under FY_[year1] and FY_[year2]
        - [year1] is financial statement Started year or Previous year.
        - [year2] is financial statement Ended year or Current year.
    4. If amounts are in lakhs, Please mention it.
    
    Extract Operating Expenses:
    - Manufacturing and operating costs
         - Sum of all items related to Manufacturing, Operating, Factory, Production expenses.
    - Power and fuel
        - Sum of all items related to Electricity, Petrol, Diesel, Gasoline, Power, Fuel, LPG, Gas Charges
    - Labour charges
        - Sum of all items related to Labour charges, Contract labour, Manpower supply, Employee contract services
    - Technical consulting charges
         - Sum of all items related to Technical consultancy, Engineering consultancy, Design consultancy, Tech advisory
    - Rent
        - Sum of all items related to Rent, Lease rentals, Premises rental
    - Repair and maintenance
        - Sum of all items related to Repair & maintenance of machinery/building/others
    - AMC charges
        - Sum of all items related to Annual maintenance contract
    - Lease hire charges
        - Sum of all items related to Lease hire, Hire charges, Equipment on lease
    - Sales and administration
        - Sum of all items related to Selling, Distribution, Marketing, Advertisement, Sales promotion, Sales commission
    - Travel
        - Sum of all items related to Travel, Travelling, Foreign travel, Local travel
    - Printing and stationary
        - Sum of all items related to Printing, Stationery, Office supplies
    
    Remaining items of Related to operating expenses of other expenses should be summed and shown as:
        - Other Operating expenses (only related to operating expenses)

    Extract Non-Operating Expenses:
    - Interest expenses:
        Description: Cost incurred on borrowings such as loans, debentures, bank overdrafts (not part of operational finance charges)
    - Loss on sale of assets / investments:
        Description: Gains from disposal of long-term property, plant, or investments
    - One-time / extraordinary expenses:
        Description: Rare, non-recurring losses not expected to repeat under normal operations
        (e.g., Litigation losses, Losses due to natural disasters (e.g., fire, flood), Penalties or fines imposed by authorities, Write-downs due to fraud or exceptional audit adjustments)
    - Amortization / Impairment of goodwill:
        Description:  Expenses related to the reduction in value of intangible assets (especially goodwill)
        (e.g., Goodwill amortization, Goodwill impairment)
    - Bad debts written off:
        Description: Unrecoverable receivables removed from books after attempts to collect fail.
        (e.g., Trade receivables written off, Doubtful debt fully provisioned and removed)
    - Provisions:
        Description:  Estimated future losses or obligations recognized in the current period
        (e.g., Provision for doubtful debts, Provision for warranty, Provision for legal claims, Provision for impairment of assets)
    - Others Non-operating Expenses (sum all):
        - Foreign exchange loss: Adverse currency fluctuation resulting in loss (non-operational)
        - Fines / penalties: Charges levied due to non-compliance or violation of laws
        - Impairment loss: Reduction in recoverable amount of fixed or financial assets
        - Miscellaneous expenses:
            - Non-core: Not related to main business activity
            - Irregular: Not periodic or foreseeable
            - Incidental: Arising due to a side effect of another activity
            - Non-classifiable: Doesn’t fit standard categories
        - Remaining items related to non-operating nature (Expenses not incurred to generate core operating revenue)

Results should be concise and accurate.""")

print(openai_extraction_result)


def get_json_results(notes_result, query_content):
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    tools = [{
        "type": "function",
        "function": {
            "name": "extract_financial_data",
            "description": query_content,
            "parameters": {
                "type": "object",
                "properties": {
                    "FY_year1": {
                        "type": "object",
                        "properties": {
                            "manufacturing_and_operating_costs": {
                                "type": "number",
                                "description": "FY_year1 Manufacturing and operating costs"
                            },
                            "power_and_fuel": {
                                "type": "number",
                                "description": "FY_year1 Power and fuel expenses"
                            },
                            "labour_charges": {
                                "type": "number",
                                "description": "FY_year1 Labour charges"
                            },
                            "technical_consulting_charges": {
                                "type": "number",
                                "description": "FY_year1 Technical consulting charges"
                            },
                            "rent": {
                                "type": "number",
                                "description": "FY_year1 Manufacturing and operating costs"
                            },
                            "repair_and_maintenance": {
                                "type": "number",
                                "description": "FY_year1 Repair and maintenance expenses"
                            },
                            "amc_charges": {
                                "type": "number",
                                "description": "FY_year1 AMC charges"
                            },
                            "lease_hire_charges": {
                                "type": "number",
                                "description": "FY_year1 Lease hire charges"
                            },
                            "sales_and_administration": {
                                "type": "number",
                                "description": "FY_year1 Sales and administration expenses"
                            },
                            "travel": {
                                "type": "number",
                                "description": "FY_year1 Travel expenses"
                            },
                            "printing_and_stationary": {
                                "type": "number",
                                "description": "FY_year1 Printing and stationary expenses"
                            },
                            "other_operating_expenses": {
                                "type": "number",
                                "description": "FY_year1 Other Expenses (only related to operating expenses)"
                            },
                            "interest_expenses": {
                                "type": "number",
                                "description": "FY_year1 Interest expenses"
                            },
                            "loss_sale_assets_investments": {
                                "type": "number",
                                "description": "FY_year1 Loss on sale of assets / investments"
                            },
                            "one_time_expense": {
                                "type": "number",
                                "description": "FY_year1 One-time / extraordinary expenses"
                            },
                            "goodwill_amortization": {
                                "type": "number",
                                "description": "FY_year1 Amortization / Impairment of goodwill"
                            },
                            "bad_debts_written_off": {
                                "type": "number",
                                "description": "FY_year1 Bad debts written off"
                            },
                            "provisions": {
                                "type": "number",
                                "description": "FY_year1 Provisions expenses"
                            },
                            "other_non_operating_expenses": {
                                "type": "number",
                                "description": "FY_year1 Other Non-Operating Expenses (only related to non-operating expenses)"
                            }
                        },
                        "required": ["manufacturing_and_operating_costs", "power_and_fuel", "labour_charges",
                                     "technical_consulting_charges", "rent", "repair_and_maintenance",
                                     "amc_charges", "lease_hire_charges", "sales_and_administration",
                                     "travel", "printing_and_stationary", "other_operating_expenses",
                                     "interest_expenses", "loss_sale_assets_investments", "one_time_expense",
                                     "goodwill_amortization", "bad_debts_written_off", "provisions", "other_non_operating_expenses"]
                    },
                    "FY_year2": {
                        "type": "object",
                        "properties": {
                            "manufacturing_and_operating_costs": {
                                "type": "number",
                                "description": "FY_year2 Manufacturing and operating costs"
                            },
                            "power_and_fuel": {
                                "type": "number",
                                "description": "FY_year2 Power and fuel expenses"
                            },
                            "labour_charges": {
                                "type": "number",
                                "description": "FY_year2 Labour charges"
                            },
                            "technical_consulting_charges": {
                                "type": "number",
                                "description": "FY_year2 Technical consulting charges"
                            },
                            "rent": {
                                "type": "number",
                                "description": "FY_year2 Manufacturing and operating costs"
                            },
                            "repair_and_maintenance": {
                                "type": "number",
                                "description": "FY_year2 Repair and maintenance expenses"
                            },
                            "amc_charges": {
                                "type": "number",
                                "description": "FY_year2 AMC charges"
                            },
                            "lease_hire_charges": {
                                "type": "number",
                                "description": "FY_year2 Lease hire charges"
                            },
                            "sales_and_administration": {
                                "type": "number",
                                "description": "FY_year2 Sales and administration expenses"
                            },
                            "travel": {
                                "type": "number",
                                "description": "FY_yea2 Travel expenses"
                            },
                            "printing_and_stationary": {
                                "type": "number",
                                "description": "FY_year2 Printing and stationary expenses"
                            },
                            "other_operating_expenses": {
                                "type": "number",
                                "description": "FY_year2 Other Expenses (only related to operating expenses)"
                            },
                            "interest_expenses": {
                                "type": "number",
                                "description": "FY_year1 Interest expenses"
                            },
                            "loss_sale_assets_investments": {
                                "type": "number",
                                "description": "FY_year2 Loss on sale of assets / investments"
                            },
                            "one_time_expense": {
                                "type": "number",
                                "description": "FY_year2 One-time / extraordinary expenses"
                            },
                            "goodwill_amortization": {
                                "type": "number",
                                "description": "FY_year2 Amortization / Impairment of goodwill"
                            },
                            "bad_debts_written_off": {
                                "type": "number",
                                "description": "FY_year2 Bad debts written off"
                            },
                            "provisions": {
                                "type": "number",
                                "description": "FY_year2 Provisions expenses"
                            },
                            "other_non_operating_expenses": {
                                "type": "number",
                                "description": "FY_year2 Other Non-Operating Expenses (only related to non-operating expenses)"
                            }
                        },
                        "required": ["manufacturing_and_operating_costs", "power_and_fuel", "labour_charges",
                                     "technical_consulting_charges", "rent", "repair_and_maintenance",
                                     "amc_charges", "lease_hire_charges", "sales_and_administration",
                                     "travel", "printing_and_stationary", "other_operating_expenses",
                                     "interest_expenses", "loss_sale_assets_investments", "one_time_expense",
                                     "goodwill_amortization", "bad_debts_written_off", "provisions", "other_non_operating_expenses"]
                    }
                },
                "required": ["FY_year1", "FY_year2"]
            }
        }
    }]

    completion = client.chat.completions.create(model="gpt-4o", tools=tools,
                                                messages=[{"role": "user", "content": notes_result}])

    tool_call = completion.choices[0].message.tool_calls[0]
    args = json.loads(tool_call.function.arguments)
    print(args["FY_year1"], "\n", args["FY_year2"])

    return args


# Converting text into JSON
get_json_results(openai_extraction_result, """
Extract the following fields from the given financial text and return them as JSON.

    For each financial year (FY_year1 and FY_year2), extract:
    
        Operating Expenses:
        - Manufacturing and operating costs
        - Power and fuel
        - Labour charges
        - Technical consulting charges
        - Rent
        - Repair and maintenance
        - AMC charges
        - Lease hire charges
        - Sales and administration
        - Travel
        - Printing and stationary
        - Other Operating expenses (only related to operating expenses)
            
        Non-Operating Expenses:
        - Interest expenses
        - Loss on sale of assets / investments
        - One-time / extraordinary expenses
        - Amortization / Impairment of goodwill
        - Bad debts written off
        - Provisions:
        - Others Non-operating Expenses (only related to non-operating expenses)
                
        If any of these item is missing, consider as 0.

    Rules:
    - FY_year1 = starting/previous year in the financial statement
    - FY_year2 = ending/current year in the financial statement
    - Preserve numeric accuracy
    - If any amount is enclosed in parentheses (e.g., (32475000)), treat it as a negative number
    - Convert lakhs or crores to actual INR values (e.g., 12.45 lakhs = 1245000)
    - If amounts are missing, return 0

Only return the parsed JSON object
""")