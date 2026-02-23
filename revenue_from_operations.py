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


openai_extraction_result = openai_extraction("Deccan healthcare.pdf", """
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
    If there is a mismatch, show the difference and the line items causing it.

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
                            "domestic_sales": {
                                "type": "number",
                                "description": "Domestic sales /Sale of traded goods / Sale of products values for FY_year1"
                            },
                            "export_sales": {
                                "type": "number",
                                "description": "Export sales for FY_year1"
                            },
                            "total_domestic_sales": {
                                "type": "number",
                                "description": "If Total Domestic sales for FY_year1"
                            },
                            "total_export_sales": {
                                "type": "number",
                                "description": "If Total Export sales for FY_year1"
                            },
                            "deduction": {
                                "type": "number",
                                "description": "Excise duty / Sales returns / Trade discounts for FY_year1"
                            }
                        },
                        "required": [
                            "domestic_sales",
                            "export_sales",
                            "deduction",
                            "total_domestic_sales",
                            "total_export_sales"
                        ]
                    },
                    "FY_year2": {
                        "type": "object",
                        "properties": {
                            "domestic_sales": {
                                "type": "number",
                                "description": "Sale of traded goods / Sale of products values/ Domestic sales FY_year2"
                            },
                            "export_sales": {
                                "type": "number",
                                "description": "Export sales for FY_year2"
                            },
                            "total_domestic_sales": {
                                "type": "number",
                                "description": "If Total Domestic sales for FY_year2"
                            },
                            "total_export_sales": {
                                "type": "number",
                                "description": "If Total Export sales for FY_year2"
                            },
                            "deduction": {
                                "type": "number",
                                "description": "Excise duty / Sales returns / Trade discounts for FY_year2"
                            }
                        },
                        "required": [
                            "domestic_sales",
                            "export_sales",
                            "deduction",
                            "total_domestic_sales",
                            "total_export_sales"
                        ]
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
        - Domestic Sales
        - Export Sales
        - Deduction
        - Total Domestic Sales
        - Total Export Sales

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
