import pymupdf, json, os, dotenv
from openai import OpenAI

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


def get_prompt(section_type):
    if section_type == "profit_loss_statement":
        return """"""
    elif section_type == "sales":
        return """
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
        Stop processing when note number identified and if next [Note number].
        3. List the items and values under FY_[year1] and FY_[year2]
            - [year1] is financial statement Started year or Previous year.
            - [year2] is financial statement Ended year or Current year.
        4. List Total Domestic and Export Sales computation.
        5. If amounts are in lakhs, Please mention it.

        Finally, check if the reported total matches the sum of the revenue components you've listed and
        check if the sum of the revenue components is equal to Total revenue from operations reported profit and loss standalone financial statement and
        check if [Note Number] same as in notes to financial statement.
        If there is a mismatch, show the difference and the line items causing it."""

    elif section_type == "other_income":
        return """
Extract all other income-related metrics from only the Standalone Financial Statements for both financial years.

Important Note :- Strictly Avoid consolidated financial statements

Focus specifically on the "Standalone Notes to the financial statements" section that contains detailed breakdowns of "Other Income".

From Profit and Loss financial statement, 
- Total revenue from operations
Read the note number of where revenue from operations
- Note number

Then, Look for the [Note number] in notes to financial statements. 
List all items and amounts comes under Other income(as written in the document).


If any values missing, consider as 0.

For term found, provide for each financial year (e.g., 2017 and 2018).:
1. The label (as written in the document).
2. The amounts (as written, preserving brackets or minus signs).
3. If amounts are in lakhs, Please mention it.
Stop processing when note number identified and if next [Note number].
4. List the items and values under FY_[year1] and FY_[year2]
    - [year1] is financial statement Started year or Previous year.
    - [year2] is financial statement Ended year or Current year."""

    else:
        raise ValueError("Unknown section type")


def run_query(section_type, client, vector_store_id, text_file):

    assistant = client.beta.assistants.create(
        name="Financial Analyst Assistant",
        instructions="You are an expert financial analyst. Use you knowledge base to answer questions about audited financial statements.",
        model="gpt-4o",
        tools=[{"type": "file_search"}],
        tool_resources={"file_search": {"vector_store_ids": [vector_store_id]}}
    )

    query_content = get_prompt(section_type)
    message_file = client.files.create(file=open(text_file, "rb"), purpose="assistants")

    thread = client.beta.threads.create(messages=[
        {"role": "user", "content": f"{query_content} \n\n Results should be concise and accurate.",
            "attachments": [{"file_id": message_file.id, "tools": [{"type": "file_search"}]}] }
    ])

    run = client.beta.threads.runs.create_and_poll(thread_id=thread.id, assistant_id=assistant.id)
    messages = list(client.beta.threads.messages.list(thread_id=thread.id, run_id=run.id))
    print(messages)
    message_content = messages[0].content[0].text

    return message_content.value


context = file_vector_store("Annual_Report_23_24.pdf") # Save PDF data into vector DB
sales_result = run_query("sales", **context)
other_income_result = run_query("other_income", **context)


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
                            "domestic_sales": {"type": "number",
                                               "description": "Domestic sales for FY_year1."
                                                              " If not, consider FY_year1 Sale of traded goods / Sale of products values "},
                            "export_sales": {"type": "number",
                                             "description": "Export sales for FY_year1"},
                            "total_domestic_sales": {"type": "number",
                                               "description": "If Total Domestic sales for FY_year1"},
                            "total_export_sales": {"type": "number",
                                                "description": "If Total Export sales for FY_year1"},
                            "deduction": {"type": "number",
                                          "description": "Deduction are Excise duty / Sales returns / Trade discounts for FY_year1"
                                                     "The amount is shown in brackets (e.g., deduction is (324.23), meaning it's a negative value)"
                                                     "The numeric value, converted to negative (e.g., (324.23) becomes -324.23)"},
                            "negative_items": {
                                "type": "array",
                                "description": "List of items (FY_year1) where the amount is shown in brackets (e.g., deduction is (324.23), meaning it's a negative value). Each item should include the label and value.",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "label": {
                                        "type": "string",
                                        "description": "The name or label of the line item with a bracketed (negative) value"
                                        },
                                        "amount": {
                                            "type": "number",
                                            "description": "The numeric value, converted to negative (e.g., (3249923) becomes -3249923)"
                                        }
                                    },
                                    "required": ["label", "amount"]
                                }
                            },
                            "other_income": {
                                "type": "array",
                                "description": "List of other income items for FY_year1",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "category": {
                                            "type": "string",
                                            "description": "Type of other income"
                                        },
                                        "amount": {
                                            "type": "number",
                                            "description": "Amount of other income in absolute (INR)"
                                        }
                                    },
                                    "required": ["category", "amount"]
                                }
                            },
                        },
                        "required": ["domestic_sales", "export_sales", "deduction", "negative_items", "other income"]
                    },
                    "FY_year2": {
                        "type": "object",
                        "properties": {
                            "domestic_sales": {"type": "number",
                                               "description": "Domestic sales for FY_year2."
                                                              " If not, consider FY_year2 Sale of traded goods / Sale of products values "},
                            "export_sales": {"type": "number",
                                             "description": "Total Export sales for FY_year2"},
                            "total_domestic_sales": {"type": "number",
                                                     "description": "If Total Domestic sales for FY_year2"},
                            "total_export_sales": {"type": "number",
                                                   "description": "If Total Export sales for FY_year2"},
                            "deduction": {"type": "number",
                                          "description": "Deduction are Excise duty / Sales returns / Trade discounts for FY_year2,"
                                                         "The amount is shown in brackets (e.g., deduction is (324.23), meaning it's a negative value)"
                                                         "The numeric value, converted to negative (e.g., (324.23) becomes -324.23)"},
                            "negative_items": {
                                "type": "array",
                                "description": "List of items (FY_year2) where the amount is shown in brackets (e.g., deduction is (324.23), meaning it's a negative value). Each item should include the label and value.",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "label": {
                                        "type": "string",
                                        "description": "The name or label of the line item with a bracketed (negative) value"
                                        },
                                        "amount": {
                                            "type": "number",
                                            "description": "The numeric value, converted to negative (e.g., (324.23) becomes -324.23)"
                                        }
                                    },
                                    "required": ["label", "amount"]
                                }
                            },
                            "other_income": {
                                "type": "array",
                                "description": "List of other income items for FY_year2",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "category": {
                                            "type": "string",
                                            "description": "Type of other income"
                                        },
                                        "amount": {
                                            "type": "number",
                                            "description": "Amount of other income"
                                        }
                                    },
                                    "required": ["category", "amount"]
                                }
                            },
                        },
                        "required": ["domestic_sales", "export_sales", "deduction", "negative_items", "other income"]
                    },
                },
                "required": ["FY_year1", "FY_year2"]
            }
        }
    }]

    completion = client.chat.completions.create(model="gpt-4o", tools=tools,
                                                messages=[{"role": "user", "content": notes_result}])

    tool_call = completion.choices[0].message.tool_calls[0]
    # print(tool_call, "tool_call result")
    args = json.loads(tool_call.function.arguments)
    print(args["FY_year1"], "\n", args["FY_year2"])

    return tool_call
