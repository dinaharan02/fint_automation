import pymupdf, os, json, dotenv
from openai import OpenAI

dotenv.load_dotenv()


def extract_profit_loss_data(file_name, query_content):

    text_file = f"{file_name.split('.')[0]}.txt"
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    doc = pymupdf.open(file_name)
    with open(text_file, "w") as new_file:
        for page in doc:
            text = page.get_text()
            new_file.write(text)

    # Upload to vector store
    vector_store = client.vector_stores.create(name="Financial Statements")
    file_streams = [open(path, "rb") for path in [file_name, text_file]]
    client.vector_stores.file_batches.upload_and_poll(vector_store_id=vector_store.id, files=file_streams)

    # Create assistant
    assistant = client.beta.assistants.create(
        name="Financial Analyst Assistant",
        instructions="You are an expert financial analyst. Use your knowledge base to answer questions about audited financial statements.",
        model="gpt-4o", tools=[{"type": "file_search"}], tool_resources={"file_search": {"vector_store_ids": [vector_store.id]}})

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

    # print(openai_result, "openai result")

    return openai_result

openai_extraction_result = extract_profit_loss_data("documents/ganesh_remedies.pdf", """
Extract the following financial items from the Standalone Profit and Loss statement:

    For each financial year (FY_year1 and FY_year2), extract amounts and notes of:
    - Revenue from operations
    - Other income
    - Cost of materials consumed
    - Purchase of stock-in-trade
    - Changes in inventories
    - Employee benefit expense
    - Finance costs
    - Depreciation and amortization expense
    - Other expenses
    
    Rules:
        - FY_year1 = starting/previous year in the financial statement
        - FY_year2 = ending/current year in the financial statement
        - Preserve numeric accuracy
        - If any amount is enclosed in parentheses (e.g., (32475000)), treat it as a negative number
        - Convert lakhs or crores to actual INR values (e.g., 12.45 lakhs = 1245000)
        - If amounts are missing, return 0

Only return the parsed JSON object
""")

def get_json_results(openai_result):

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    tools = [{"type": "function",
        "function": {
            "name": "extract_financial_data",
            "description": "Extracts specific items, notes from a standalone profit and loss statement for two financial years.\n\n(e,g,. 2023 - 2024)\nFY_YEAR:\n- FY_year1 is Starting year (previous year - 2023)\n- FY_year2 is Ending year (current year - 2024)",
            "parameters": {
                "type": "object",
                "properties": {
                    "FY_year1": {
                        "type": "object",
                        "properties": {
                            "revenue_from_operations": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Revenue from Operations FY_year1"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Revenue from Operations FY_year1"
                                    }
                                }
                            },
                            "other_income": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Other Income FY_year1"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Other Income FY_year1"
                                    }
                                }
                            },
                            "cost_raw_materials_consumed": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Cost of Raw materials Consumed FY_year1"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Cost of Raw materials Consumed FY_year1"
                                    }
                                }
                            },
                            "purchase_stock_trade": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Purchase of Stock in Trade/ Cost of Purchases/ Purchases FY_year1"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Purchase of Stock in Trade/ Cost of Purchases/ Purchases FY_year1"
                                    }
                                }
                            },
                            "changes_inventories": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Changes in Inventories FY_year1"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Changes in Inventories FY_year1"
                                    }
                                }
                            },
                            "employee_benefits": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Employee Benefits Expenses FY_year1"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Employee Benefits Expenses FY_year1"
                                    }
                                }
                            },
                            "other_expenses": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Other Expenses FY_year1"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Other Expenses FY_year1"
                                    }
                                }
                            },
                            "financial_costs": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Financial Costs FY_year1"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Financial Costs FY_year1"
                                    }
                                }
                            },
                            "depreciation_amortization": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Depreciation and Amortization Expenses FY_year1"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Depreciation and Amortization Expenses FY_year1"
                                    }
                                }
                            }
                        },
                        "required": ["revenue_from_operations", "other_income", "cost_raw_materials_consumed",
                                     "purchase_stock_trade",
                                     "changes_inventories", "employee_benefits", "other_expenses", "financial_costs",
                                     "depreciation_amortization"]
                    },
                    "FY_year2": {
                        "type": "object",
                        "properties": {
                            "revenue_from_operations": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Revenue from Operations FY_year2"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Revenue from Operations FY_year2"
                                    }
                                }
                            },
                            "other_income": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Other Income FY_year2"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Other Income FY_year2"
                                    }
                                }
                            },
                            "cost_raw_materials_consumed": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Cost of Raw materials Consumed FY_year2"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Cost of Raw materials Consumed FY_year2"
                                    }
                                }
                            },
                            "purchase_stock_trade": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Purchase of Stock in Trade/ Cost of Purchases/ Purchases FY_year2"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Purchase of Stock in Trade/ Cost of Purchases/ Purchases FY_year2"
                                    }
                                }
                            },
                            "changes_inventories": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Changes in Inventories FY_year2"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Changes in Inventories FY_year2"
                                    }
                                }
                            },
                            "employee_benefits": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Employee Benefits Expenses FY_year2"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Employee Benefits Expenses FY_year2"
                                    }
                                }
                            },
                            "other_expenses": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Other Expenses FY_year2"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Other Expenses FY_year2"
                                    }
                                }
                            },
                            "financial_costs": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Financial Costs FY_year2"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Financial Costs FY_year2"
                                    }
                                }
                            },
                            "depreciation_amortization": {
                                "type": "object",
                                "properties": {
                                    "note_number": {
                                        "type": "number",
                                        "description": "Depreciation and Amortization Expenses FY_year2"
                                    },
                                    "amount": {
                                        "type": "number",
                                        "description": "Depreciation and Amortization Expenses FY_year2"
                                    }
                                }
                            }
                        },
                        "required": ["revenue_from_operations", "other_income", "cost_raw_materials_consumed",
                                     "purchase_stock_trade",
                                     "changes_inventories", "employee_benefits", "other_expenses", "financial_costs",
                                     "depreciation_amortization"]
                    }
                },
                "required": ["FY_year1", "FY_year2"]
            }
        }
    }]

    completion = client.chat.completions.create(model="gpt-4o", tools=tools,
                                                messages=[{"role": "user", "content": openai_result}])

    tool_call = completion.choices[0].message.tool_calls[0]
    args = json.loads(tool_call.function.arguments)
    print(args, "args")
    # print(args["FY_year1"], "\n", args["FY_year2"])

    return args

get_json_results(openai_extraction_result)