import pymupdf, os, json, dotenv
from openai import OpenAI

dotenv.load_dotenv()

def openai_extraction(file_name, query_content):

    text_file = f"{file_name.split(".")[0]}.txt"
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    doc = pymupdf.open(file_name)

    with open(text_file, "w") as new_file:
      for page in doc: # iterate the document pages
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
                    "attachments": [{ "file_id": message_file.id, "tools": [{"type": "file_search"}]}]}

    thread = client.beta.threads.create(messages=[message_data])
    run = client.beta.threads.runs.create_and_poll(thread_id=thread.id, assistant_id=assistant.id)

    messages = list(client.beta.threads.messages.list(thread_id=thread.id, run_id=run.id))
    message_content = messages[0].content[0].text
    annotations = message_content.annotations
    for index, annotation in enumerate(annotations):
      message_content.value = message_content.value.replace(annotation.text, f"[{index}]")

    openai_result = message_content.value

    return openai_result

openai_extraction_result = openai_extraction("Annual_Report_23_24.pdf", """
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
        If any values are missing, consider them as 0.
    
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
                            "cost_of_raw_materials": {
                                "type": "number",
                                "description": "Cost of Raw Materials amount in absolute number for FY_year1",
                            },
                            "imported": {
                                "type": "number",
                                "description": "Imported of cost of Raw Materials amount in absolute number for FY_year1,"
                                               "if not available, consider as 0."
                            },
                            "indigenous": {
                                "type": "number",
                                "description": "Indigenous of cost of Raw Materials amount in absolute number for FY_year1,"
                                               "if not available, consider as cost of raw materials amount in absolute number."
                            },
                        },
                        "required": ["cost_of_raw_materials", "imported", "indigenous"]
                    },
                    "FY_year2": {
                        "type": "object",
                        "properties": {
                            "cost_of_raw_materials": {
                                "type": "number",
                                "description": "Cost of Raw Materials amount in absolute number for FY_year2",
                            },
                            "imported": {
                                "type": "number",
                                "description": "Imported of cost of Raw Materials amount in absolute number for FY_year2,"
                                               "if not available, consider as 0."
                            },
                            "indigenous": {
                                "type": "number",
                                "description": "Indigenous of cost of Raw Materials amount in absolute number for FY_year2,"
                                               "if not available, consider as cost of raw materials amount in absolute number."
                            },
                        },
                        "required": ["cost_of_raw_materials", "imported", "indigenous"]
                    },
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
    
    - cost_of_raw_materials: Total cost of raw materials consumed (convert to absolute INR if in lakhs or crores).
    - imported: Cost of imported raw materials (use 0 if not available).
    - indigenous: Cost of indigenous raw materials (use cost_of_raw_materials if imported not available and indigenous not separately mentioned).
    
    Rules:
    - FY_year1 = starting/previous year in the financial statement
    - FY_year2 = ending/current year in the financial statement
    - Preserve numeric accuracy
    - If any amount is enclosed in parentheses (e.g., (32475000)), treat it as a negative number
    - Convert lakhs or crores to actual INR values (e.g., 12.45 lakhs = 1245000)
    - If amounts are missing, return 0

Only return the parsed JSON object. """)
