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
    - If values are only found in the Notes, mention the corresponding note number(s)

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
                            "depreciation_amortization": {
                                "type": "number",
                                "description": "Depreciation and Amortization FY_year1"
                            }
                        },
                        "required": ["depreciation_amortization"]
                    },
                    "FY_year2": {
                        "type": "object",
                        "properties": {
                            "depreciation_amortization": {
                                "type": "number",
                                "description": "Depreciation and Amortization FY_year2"
                            }
                        },
                        "required": ["depreciation_amortization"]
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
    - Total of Depreciation and Amortization

    Rules:
    - FY_year1 = starting/previous year in the financial statement
    - FY_year2 = ending/current year in the financial statement
    - Preserve numeric accuracy
    - If any amount is enclosed in parentheses (e.g., (32475000)), treat it as a negative number
    - Convert lakhs or crores to actual INR values (e.g., 12.45 lakhs = 1245000)
    - If amounts are missing, return 0

Only return the parsed JSON object
""")
