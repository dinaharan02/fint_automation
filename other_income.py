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


openai_extraction_result = openai_extraction("Khemani distributors.pdf", """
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
                - Remaining items of Related to non-operating income (Incomes not directly tied to core operations)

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
                            "interest_income": {
                                "type": "number",
                                "description": "FY_year1 Interest income"
                            },
                            "dividend_income": {
                                "type": "number",
                                "description": "FY_year1 Dividend income"
                            },
                            "profit_sale_assets_investments": {
                                "type": "number",
                                "description": "FY_year1 Profit on sale of assets / investments"
                            },
                            "one_time_income": {
                                "type": "number",
                                "description": "FY_year1 One-time income"
                            },
                            "other_non_operating_income": {
                                "type": "number",
                                "description": "FY_year1 Others Non-operating Income"
                            }
                        },
                        "required": ["interest_income", "dividend_income", "profit_sale_assets_investments",
                                     "one_time_income", "other_non_operating_income"]
                    },
                    "FY_year2": {
                        "type": "object",
                        "properties": {
                            "interest_income": {
                                "type": "number",
                                "description": "FY_year2 Interest income"
                            },
                            "dividend_income": {
                                "type": "number",
                                "description": "FY_year2 Dividend income"
                            },
                            "profit_sale_assets_investments": {
                                "type": "number",
                                "description": "FY_year2 Profit on sale of assets / investments"
                            },
                            "one_time_income": {
                                "type": "number",
                                "description": "FY_year2 One-time income"
                            },
                            "other_non_operating_income": {
                                "type": "number",
                                "description": "FY_year2 Others Non-operating Income"
                            }
                        },
                        "required": ["interest_income", "dividend_income", "profit_sale_assets_investments",
                                     "one_time_income", "other_non_operating_income"]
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
        Non-Operating Income:
            - Interest income
            - Dividend income
            - Profit on sale of assets / investments
            - One-time income
            - Others Non-operating Income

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
