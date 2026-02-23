import pymupdf, json, os, dotenv, time, openai
from openai import OpenAI
import openpyxl
from openpyxl.styles import Font

dotenv.load_dotenv()

def file_vector_store(file_name):
    text_file = f"{file_name.split('.')[0]}.txt"

    if not os.path.exists(text_file):
        doc = pymupdf.open(file_name)
        with open(text_file, "w") as new_file:
            for page in doc:
                new_file.write(page.get_text())

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    vector_store = client.vector_stores.create(name="Financial Statements")

    # Upload both PDF and extracted text
    file_paths = [file_name, text_file]
    file_streams = [open(path, "rb") for path in file_paths]
    client.vector_stores.file_batches.upload_and_poll(
        vector_store_id=vector_store.id, files=file_streams)

    return {
        "client": client,
        "vector_store_id": vector_store.id,
        "text_file": text_file
    }

def create_financial_assistant(client, vector_store_id):
    assistant = client.beta.assistants.create(
        name="Financial Analyst Assistant",
        instructions="You are an expert financial analyst. Use your knowledge base to answer questions about audited financial statements.",
        model="gpt-4o",
        tools=[{"type": "file_search"}],
        tool_resources={"file_search": {"vector_store_ids": [vector_store_id]}}
    )
    return assistant.id

def wait_for_existing_run_to_finish(client, thread_id):
    """
    Waits until any active run on the thread finishes (completed, failed, expired, or cancelled).
    """
    print("Checking for active runs...")
    for _ in range(30):  # Max ~60 seconds
        runs = client.beta.threads.runs.list(thread_id=thread_id).data
        active_runs = [r for r in runs if r.status in ["queued", "in_progress"]]

        if not active_runs:
            return  # No active runs, safe to proceed

        print(f"Active run found (status: {active_runs[0].status}). Waiting...")
        time.sleep(2)

    raise RuntimeError("Timeout: Active run did not complete within expected time.")


def run_query(query_content, client, assistant_id, max_attempts=3):
    thread = client.beta.threads.create(messages=[{"role": "user", "content": query_content}])

    for attempt in range(max_attempts):
        print(f"[Attempt {attempt + 1}] Running assistant...")

        # Wait for any active run to finish
        try:
            wait_for_existing_run_to_finish(client, thread.id)
        except RuntimeError as e:
            print(str(e))
            time.sleep(5)
            continue

        try:
            run = client.beta.threads.runs.create(thread_id=thread.id, assistant_id=assistant_id)
        except openai.BadRequestError as e:
            print("BadRequestError while creating run:", str(e))
            time.sleep(5)
            continue

        # Poll the current run
        for _ in range(30):  # ~60 seconds
            run_status = client.beta.threads.runs.retrieve(thread_id=thread.id, run_id=run.id)

            if run_status.status == "completed":
                messages = list(client.beta.threads.messages.list(thread_id=thread.id))
                if messages and messages[0].content:
                    return messages[0].content[0].text.value
                else:
                    print("Assistant run completed but returned empty message.")
                    break

            elif run_status.status in ["failed", "cancelled", "expired"]:
                print(f"Run failed with status: {run_status.status}. Retrying...")
                break

            time.sleep(2)

        print("Run not successful or empty. Retrying after delay...")
        time.sleep(5)

    raise RuntimeError("Failed to complete assistant run after multiple attempts.")


def get_prompt(section_type):

    if section_type == "profit_loss_statement":
        return """
            Extract the following financial items from the Standalone Profit and Loss statement:

            Items (includes Note number):
            - Revenue from operations
            - Other income
            - Cost of materials consumed
            - Purchase of stock-in-trade
            - Changes in inventories
            - Employee benefit expense
            - Finance costs
            - Depreciation and amortization expense
            - Other expenses

            For each item, return:
            1. The label as it appears in the document.
            2. If any amount or note number is not available, consider as 0.
            3. The corresponding amounts for both FY 2023 and FY 2024 (as written, preserving formatting like brackets for negatives).
            4. If the amount is in **lakhs**, convert it into **absolute value** (multiply by 100,000) while preserving formatting like brackets.
            5. Especially, if there is a Note number, include it. If not Note number, consider as 0.
            6. Ignore any data from Consolidated statements — extract only from Standalone data.

            (e,g,. 2023 - 2024)
            FY_YEAR:
            - FY_year1 is Starting year (previous year-2023)
            - FY_year2 is Ending year (current year-2024) """

    elif section_type == "revenue_from_operations":
        return f"""
        Extract all revenue-related metrics from only the Standalone Financial Statements for both financial years.

        Important Note :- Strictly Avoid consolidated financial statements

        Focus specifically on the "Standalone Notes to the financial statements" section that contains detailed breakdowns of "Revenue From Operations".

        From Profit and Loss financial statement,
        - Total revenue from operations
        Read the note number of where revenue from operations
        - Note number

        Then, Look for the [Note number] in notes to financial statements.
        Search for items and amounts associated with:
        - Sale of traded goods
        - Sale of products
        - Export Sales (Rest of World)
        - Domestic Sales (In India)
        - Revenue from Operations
        - Excise duty / Sales returns / Trade discounts

        Important:
        - If sector-wise (e.g., Automobile, Solar, Pharma, IT, etc.) breakup is provided under Domestic or Export sales, compute the **total** of all sector amounts.
          - Total Domestic Sales = Pharma + IT + Solar + Bank + Automobile sales.
          - Don't Sum like total Domestic sales = Domestics sales + export sales.
          - Same for Total Export Sales.

        If any values missing, consider as 0.

        For each term found, provide for each financial year (e.g., 2017 and 2018).:
        1. The label (as written in the document).
        2. The amounts (as written, preserving brackets or minus signs).
        3. If the amount is in **lakhs**, convert it into **absolute value** (multiply by 100,000) while preserving formatting like brackets.
        Stop processing when note number identified and if next [Note number].
        4. List the items and values under FY_[year1] and FY_[year2]
            - [year1] is financial statement Started year or Previous year.
            - [year2] is financial statement Ended year or Current year.
        5. List Total Domestic and Export Sales computation.
        

        Finally, check if the reported total matches the sum of the revenue components you've listed and
        check if the sum of the revenue components is equal to Total revenue from operations reported profit and loss standalone financial statement and
        check if [Note Number] same as in notes to financial statement.
        If there is a mismatch, show the difference and the line items causing it."""

    elif section_type == "other_income":
        return f"""
        Extract all Other Income - related metrics from only the Standalone Financial Statements for both financial years.

        Important Note :- Strictly Avoid consolidated financial statements
        
        Focus specifically on the "Standalone Notes to the financial statements" section that contains detailed breakdowns of "Other Income".
        
            From Profit and Loss financial statement, 
            - Other Income
        
            Read the note number of where Other Income
            - Note number
            Then, Look for the [Note number] in notes to financial statements.
            - List all items and amounts comes under Other Income note [Note number].
        
            If Other Income is 0 or not specified stop the processing.
            And consider, Other Income as 0.
        
            For each term found, provide for each financial year (e.g., 2017 and 2018):
            1. The label (as written in the document).
            2. The amounts (as written, preserving brackets or minus signs).
            Stop processing when note number identified and if next [Note number].
            3. List the items and values under FY_[year1] and FY_[year2]
                - [year1] is financial statement Started year or Previous year.
                - [year2] is financial statement Ended year or Current year.
            4. If amounts are in lakhs, Please mention it.
        
            Specifically extract and list these items individually (if found under Other Income):
                Non-Operating Income:
                    - Interest income:
                        Description: Earnings from cash deposits, bonds, or other financial instruments
                    - Dividend income:
                        Description: Earnings from investments in shares of other companies
                    - Profit on sale of assets / investments:
                        Description: Gains from disposal of long-term property, plant, or investments
                    - One-time income:
                        Description: Irregular, non-recurring gains (e.g., insurance claims, legal recoveries, write-backs)
                    - Others Non-operating Income (sum all):
                        - Foreign exchange gain: Favorable currency conversion differences (non-core)
                        - Rental income: Income from leasing assets (only if not part of primary business)
                        - Revaluation gain: Fair value changes in investments or remeasured properties
                        - Recovery of bad debts: Money recovered from previously written-off receivables
                        - Miscellaneous income:
                            - Non-core: Not from core business operations
                            - Irregular: Not routine or frequent
                            - Incidental: Secondary result of another action
                            - Non-classifiable: Doesn’t fall under standard income categories
                        - Remaining items of Related to non-operating income (Incomes not directly tied to core operations) """

    elif section_type == "cost_of_raw_materials":
        return f"""
        Extract all cost of raw materials, from only the Standalone Financial Statements for both financial years.

        Important Note: Strictly avoid consolidated financial statements
        
        Focus specifically on the "Standalone Notes to the financial statements" section that contains detailed breakdowns of "Cost of raw materials".
            From Profit and Loss financial statement,
                - Cost of materials / Cost of raw materials consumed
            
            If Cost of materials / Cost of raw materials consumed is 0 or not specified, stop the processing.
            And consider, Total cost of raw materials as 0.
            
            If Cost of materials / Cost of raw materials consumed is mentioned:
                Read the note number of where cost of raw materials is disclosed
                    - Note number
                Then, look for the [Note number] in notes to financial statements
                    - List all items and amounts that come under Cost of raw materials consumed note [Note number]
                If any values are missing, consider them as 0.
            
            For each term found, provide for each financial year (e.g., 2017 and 2018):
                1. The label (as written in the document).
                2. The amounts (as written, preserving brackets or minus signs).
                3. Stop processing when note number identified ends or next [Note number] begins.
                4. List the items and values under FY_[year1] and FY_[year2]
                    - [year1] is financial statement Started year or Previous year
                    - [year2] is financial statement Ended year or Current year
                
                If amounts are in lakhs, please mention it.
            
            Finally, verify the following:
                Sum the listed items and calculate the total
                Check if the calculated total is equal to the Cost of raw materials consumed from Profit and Loss (Standalone) statement
                Check if [Note Number] is the same as in notes to financial statement
                
                If there is a mismatch, show the difference and the line items causing it.
            
            Additionally:
            Look for the Imported and Indigenous of Cost of Raw Materials in the available Notes to Accounts.
            
            Check if any breakdown of Raw Materials Consumed is provided as:
                - Imported
                - Indigenous
            
            If mentioned, provide for each financial year:
                - The label (as written in the document)
                - The amounts (as written)
                If any values are missing, consider them as 0. """

    elif section_type == "changes_inventories":
        return f"""
        Extract all change in inventories metrics, from only the Standalone Financial Statements for both financial years.

        Important Note :- Strictly Avoid consolidated financial statements

        Focus specifically on the "Standalone Notes to the financial statements" section that contains detailed breakdowns of "Changes in Inventories".

            From Profit and Loss financial statement, 
            - Changes in Inventories

            If Changes in Inventories is 0 or not specified stop the processing.
            And consider, Total Changes in Inventories as 0.

            If Changes in Inventories is mentioned.
                Read the note number of where Changes in Inventories
                - Note number
                Then, Look for the [Note number] in notes to financial statements.
                - List all items and amounts comes under Changes in Inventories consumed note [Note number].

            If any values missing, consider as 0.

            For each term found, provide for each financial year (e.g., 2017 and 2018).:
            1. The label (as written in the document).
            2. The amounts (as written, preserving brackets or minus signs).
            Stop processing when note number identified and if next [Note number].
            3. List the items and values under FY_[year1] and FY_[year2]
                - [year1] is financial statement Started year or Previous year.
                - [year2] is financial statement Ended year or Current year.
            4. If the amount is in **lakhs**, convert it into **absolute value** (multiply by 100,000) while preserving formatting like brackets.

            Finally, check you've listed items and calculate it and check if the calculated value is equal to Changes in Inventories
            from operations reported profit and loss standalone financial statement and
            check if [Note Number] same as in notes to financial statement.
            If there is a mismatch, show the difference and the line items causing it."""

    elif section_type == "purchase_stock_trade":
        return f"""
        Extract all Purchase of Stock in Trade/ Cost of Purchases/ Purchases - related metrics from only the Standalone Financial Statements for both financial years.

        Important Note :- Strictly Avoid consolidated financial statements
        
        Focus specifically on the "Standalone Notes to the financial statements" section that contains detailed breakdowns of "Purchase of Stock in Trade".
        
            From Profit and Loss financial statement, 
            - Purchase of Stock in Trade
        
            Read the note number of where Purchase of Stock in Trade
            - Note number
            
            Strictly avoid cost of raw materials.
        
            If Purchase of Stock in Trade is 0 or NIL or not specified stop the processing.
            And consider,  Purchase of Stock in Trade as 0.
        
            For each term found, provide for each financial year (e.g., 2017 and 2018):
            1. The label (as written in the document).
            2. The amounts (as written, preserving brackets or minus signs).
            Stop processing when note number identified and if next [Note number].
            3. List the items and values under FY_[year1] and FY_[year2]
                - [year1] is financial statement Started year or Previous year.
                - [year2] is financial statement Ended year or Current year.
            4. If amounts are in lakhs, Please mention it.
        
            Finally, check if [Note Number] same as in notes to financial statement.
            If there is a mismatch, show the difference and the line items causing it. """

    elif section_type == "depreciation_amortization":
        return f"""
        Extract all Depreciation and Amortization expenses from only the Standalone Financial Statements for both financial years.
        
        Important Note: Strictly avoid consolidated financial statements.
        
        Primary Objective:
        From the Standalone Profit and Loss statement:
            - Locate any of the following:
                - "Depreciation and Amortization Expense"
                - "Depreciation expense"
                - "Amortization expense"
                - Or similar variations
        
        If the above are **directly listed in P&L**, extract them as:
            1. The exact label as written in the document
            2. The corresponding amount for each year (FY_year1 and FY_year2)
            3. Preserve brackets if amounts are enclosed in parentheses (e.g., (32475623)). Do not convert them into negative — keep as-is
            4. Clearly indicate the unit if mentioned (lakhs, crores, etc.)
        
        If **Depreciation and Amortization is grouped** under a general heading such as:
            - "Other Expenses"
            - "Operating Expenses"
            - "Cost of Sales"
            - "Administrative Expenses"
        
        Then:
            - Identify and extract the corresponding **note number**
            - Go to that **note** in the Notes to Accounts section
            - Locate the line items related to:
                - "Depreciation"
                - "Amortization"
            - Extract their values individually for FY_year1 and FY_year2
        
        If any values are missing, consider them as 0.
        
        If multiple depreciation values are spread across functional classifications (e.g., Cost of Goods Sold, Admin Expenses), extract and list each classification and their D&A values separately, along with totals.
        
        For each financial year (e.g., 2017 and 2018):
            - Provide a breakdown of:
                - Depreciation
                - Amortization
                - Their totals
        
        Final Output Should Include:
            - Each term’s label (as written)
            - Corresponding values for FY_year1 and FY_year2
            - If amounts are in lakhs or crores, mention the unit
            - If values are only found in the Notes, mention the corresponding note number(s) """

    elif section_type == "employee_benefits":
        return f"""
        Extract all Employee Benefits metrics, from only the Standalone Financial Statements for both financial years.

        Important Note :- Strictly Avoid consolidated financial statements
        
        Focus specifically on the "Standalone Notes to the financial statements" section that contains detailed breakdowns of "Employee Benefits".
        
            From Profit and Loss financial statement, 
            - Employee Benefits
        
            If Employee Benefits is 0 or not specified stop the processing.
            And consider, Total Employee Benefits as 0.
        
            If Employee Benefits is mentioned.
                Read the note number of where Employee Benefits
                - Note number
                Then, Look for the [Note number] in notes to financial statements.
                - List all items and amounts comes under Employee Benefits consumed note [Note number].
        
            If any values missing, consider as 0.
        
            For each term found, provide for each financial year (e.g., 2017 and 2018).:
            1. The label (as written in the document).
            2. The amounts (as written, preserving brackets or minus signs).
            Stop processing when note number identified and if next [Note number].
            3. List the items and values under FY_[year1] and FY_[year2]
                - [year1] is financial statement Started year or Previous year.
                - [year2] is financial statement Ended year or Current year.
            4. If the amount is in **lakhs**, convert it into **absolute value** (multiply by 100,000) while preserving formatting like brackets.
        
            Finally, check you've listed items and calculate it and check if the calculated value is equal to Changes in Inventories
            from operations reported profit and loss standalone financial statement and
            check if [Note Number] same as in notes to financial statement.
            If there is a mismatch, show the difference and the line items causing it. """

    elif section_type == "other_expenses":
        return f"""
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
                - Remaining items related to non-operating nature (Expenses not incurred to generate core operating revenue)"""

    elif section_type == "financial_costs":
        return f"""
        Extract all Finance Costs - related metrics from only the Standalone Financial Statements for both financial years.

        Important Note :- Strictly Avoid consolidated financial statements
        
        Focus specifically on the "Standalone Notes to the financial statements" section that contains detailed breakdowns of "Finance Costs".
        
            From Profit and Loss financial statement, 
            - Finance Costs
            
            Read the note number of where Finance Costs
            - Note number
            Then, Look for the [Note number] in notes to financial statements.
            - List all items and amounts comes under Finance Costs note [Note number].
        
            If Finance Costs is 0 or not specified stop the processing.
            And consider, Finance Costs as 0.
        
            For each term found, provide for each financial year (e.g., 2017 and 2018):
            1. The label (as written in the document).
            2. The amounts (as written, preserving brackets or minus signs).
            Stop processing when note number identified and if next [Note number].
            3. List the items and values under FY_[year1] and FY_[year2]
                - [year1] is financial statement Started year or Previous year.
                - [year2] is financial statement Ended year or Current year.
            4. If amounts are in lakhs, Please mention it.
            
            From Finance costs items:
            Sum of these below items and label as "Finance Costs":
                - Interest on loans
                - Interest on borrowings
                - Interest on term loans
                - Interest on working capital loans (cash credit, overdraft)
                - Interest on debentures / bonds
                - Interest on lease liabilities
                - Interest on inter-corporate deposits
                - Interest on buyer's/supplier's credit
                - Interest on acceptances/usance bills
         
            Sum of these below items and label as "Other Finance Costs":
                - Financing expenses
                - Financial charges
                - Bank charges
                - Loan processing fees / charges
                - Loan arrangement charges
                - Commitment charges
                - Amortisation of ancillary borrowing costs
                - Discount on issue of debentures/bonds (amortised portion)
                - Others
                
            Define the sum of items for "Finance Costs" and "Other Finance Costs" in details."""

    else:
        return None

def get_json_results(openai_result, tools, max_attempts=3, delay=3):
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    for attempt in range(max_attempts):
        try:
            print(f"[Attempt {attempt + 1}] Parsing OpenAI result to JSON...")
            completion = client.chat.completions.create(model="gpt-4o", tools=tools,
                messages=[{"role": "user", "content": openai_result}])

            tool_call = completion.choices[0].message.tool_calls[0]
            args = json.loads(tool_call.function.arguments)

            return args

        except (json.JSONDecodeError, AttributeError, IndexError) as parse_error:
            print(f"Parsing error on attempt {attempt + 1}: {parse_error}")
            time.sleep(delay)

        except Exception as e:
            print(f"Unexpected error on attempt {attempt + 1}: {e}")
            time.sleep(delay)

    print("Failed to convert OpenAI result to JSON after multiple attempts.")
    return None

def financial_data_process(file_name):

    functions = load_json_file()
    profit_loss_statement_data = {"FY_year1":
                                      {"revenue_from_operations": {"note_number": 0, "amount": 0},
                                       "other_income": {"note_number": 0, "amount": 0},
                                       "cost_of_raw_materials": {"note_number": 0, "amount": 0},
                                       "purchase_stock_trade": {"note_number": 0, "amount": 0},
                                       "changes_inventories": {"note_number": 0, "amount": 0},
                                       "employee_benefits": {"note_number": 0, "amount": 0},
                                       "other_expenses": {"note_number": 0, "amount": 0},
                                       "financial_costs": {"note_number": 0, "amount": 0},
                                       "depreciation_amortization": {"note_number": 0, "amount": 0}
                                       },
                                  "FY_year2":
                                      {"revenue_from_operations": {"note_number": 0, "amount": 0},
                                       "other_income": {"note_number": 0, "amount": 0},
                                       "cost_of_raw_materials": {"note_number": 0, "amount": 0},
                                       "purchase_stock_trade": {"note_number": 0, "amount": 0},
                                       "changes_inventories": {"note_number": 0, "amount": 0},
                                       "employee_benefits": {"note_number": 0, "amount": 0},
                                       "other_expenses": {"note_number": 0, "amount": 0},
                                       "financial_costs": {"note_number": 0, "amount": 0},
                                       "depreciation_amortization": {"note_number": 0, "amount": 0}
                                       },
                                  }
    cma_report_data = {}
    context = file_vector_store(file_name)
    client = context["client"]
    vector_store_id = context["vector_store_id"]
    assistant_id = create_financial_assistant(client, vector_store_id)
    # financial_statement_items = ["profit_loss_statement", "revenue_from_operations"]
    financial_statement_items = ["profit_loss_statement", "revenue_from_operations", "other_income",
                                 "cost_of_raw_materials", "changes_inventories", "purchase_stock_trade",
                                 "depreciation_amortization", "employee_benefits", "other_expenses", "financial_costs"]

    for fin_item in financial_statement_items:
        if fin_item == "profit_loss_statement":
            query_content = get_prompt(fin_item)
            run_query_results = run_query(query_content, client, assistant_id)
            profit_loss_function_tool = functions.get(fin_item)
            json_results = get_json_results(run_query_results, profit_loss_function_tool)
            print(json_results, "profit and loss")
            profit_loss_statement_data.update(json_results)
        else:
            if "FY_year1" in profit_loss_statement_data and "FY_year2" in profit_loss_statement_data:
                year1 = profit_loss_statement_data["FY_year1"]
                year2 = profit_loss_statement_data["FY_year2"]
                if fin_item in year1 and fin_item in year2:
                    if "note_number" in year1[fin_item] and "amount" in year1[fin_item]:
                        note_number = year1[fin_item]["note_number"]
                        # year1_total_amount = year1[fin_item]["amount"]
                        # year2_total_amount = year2[fin_item]["amount"]
                        if note_number != 0:
                            query_content = get_prompt(fin_item)
                            run_query_results = run_query(query_content, client, assistant_id)
                            function_tool_data = functions.get(fin_item)
                            json_results = get_json_results(run_query_results, function_tool_data)
                            if json_results:
                                cma_report_data.update({fin_item: json_results})
                            else:
                                return None
                        else:
                            print(note_number, "No note number")
                    else:
                        print(profit_loss_statement_data[fin_item], "No profit_loss_statement_data[fin_item]")
                else:
                    print(fin_item, profit_loss_statement_data, "No fin data")
            else:
                print("No FY_year1, FY_year2")

    print(cma_report_data, "CMA report")

    return cma_report_data

def load_json_file():
    with open("function_schema.json", "r", encoding="utf-8") as file:
        return json.load(file)

def json_to_excel(pdf_file):

    data = financial_data_process(pdf_file)
    excel_file = f"{pdf_file.split('.')[0]}.xlsx"
    if data:
        # Create workbook and sheet
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Financial Data"

        # Add header
        ws.append(["Particular", "FY Year1", "FY Year2"])
        ws["A1"].font = ws["B1"].font = ws["C1"].font = Font(bold=True)

        # Write data
        for section, years in data.items():
            ws.append([section.replace("_", " ").title()])
            for item in data[section]["FY_year1"].keys():
                row = [
                    "  " + item.replace("_", " ").title(),
                    data[section]["FY_year1"].get(item, ""),
                    data[section]["FY_year2"].get(item, "")
                ]
                ws.append(row)

        # Set column widths
        ws.column_dimensions["A"].width = 50
        ws.column_dimensions["B"].width = 20
        ws.column_dimensions["C"].width = 20
        # Save to file
        wb.save(excel_file)
    else:
        print("No data available")

json_to_excel("documents/Trident_Techlabs_annual_report 23-24.pdf")