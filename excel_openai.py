import pandas as pd

# Provided JSON-like data (shortened variable name for readability)
data = {
  "revenue_from_operations": {
    "FY_year1": {
      "domestic_sales": 2366872000,
      "export_sales": 9028000,
      "total_domestic_sales": 2500583000,
      "total_export_sales": 0,
      "deduction": 13261000
    },
    "FY_year2": {
      "domestic_sales": 2528062000,
      "export_sales": 7492000,
      "total_domestic_sales": 2500583000,
      "total_export_sales": 0,
      "deduction": 27479000
    }
  },
  "other_income": {
    "FY_year1": {
      "list_other_income": [
        {
          "category": "Interest on loans to subsidiaries",
          "amount": 46282000
        },
        {
          "category": "Interest on fixed deposits",
          "amount": 513000
        },
        {
          "category": "Dividend from equity instruments",
          "amount": 20000
        },
        {
          "category": "Rental income",
          "amount": 25478000
        },
        {
          "category": "Royalty Income",
          "amount": 8557000
        },
        {
          "category": "Net gain on financial assets mandatorily carried at fair value",
          "amount": 2843000
        }
      ]
    },
    "FY_year2": {
      "list_other_income": [
        {
          "category": "Other financial assets carried at amortized cost",
          "amount": 1301000
        },
        {
          "category": "Interest on loans to subsidiaries",
          "amount": 36415000
        },
        {
          "category": "Dividend from equity instruments",
          "amount": 0
        },
        {
          "category": "Rental income",
          "amount": 24572000
        },
        {
          "category": "Net gain on financial assets mandatorily carried at fair value",
          "amount": 1509000
        }
      ]
    }
  },
  "cost_of_raw_materials": {
    "FY_year1": {
      "list_cost_of_raw_materials": [
        {
          "category": "Opening Stock",
          "amount": 208816000
        },
        {
          "category": "Add: Purchases during the Year",
          "amount": 2462632000
        },
        {
          "category": "Less: Closing Stock",
          "amount": 157744000
        },
        {
          "category": "Total Cost of Raw Materials Consumed",
          "amount": 2513704000
        }
      ]
    },
    "FY_year2": {
      "list_cost_of_raw_materials": [
        {
          "category": "Opening Stock",
          "amount": 157744000
        },
        {
          "category": "Add: Purchases during the Year",
          "amount": 2546673000
        },
        {
          "category": "Less: Closing Stock",
          "amount": 191921000
        },
        {
          "category": "Total Cost of Raw Materials Consumed",
          "amount": 2512496000
        }
      ]
    }
  },
  "changes_inventories": {
    "FY_year1": {
      "list_changes_inventories": [
        {
          "category": "Inventories at the end of the year - Finished goods",
          "amount": 922.87
        },
        {
          "category": "Inventories at the end of the year - Work-in-progress",
          "amount": 1180.05
        },
        {
          "category": "Inventories at the beginning of the year - Finished goods",
          "amount": 479.77
        },
        {
          "category": "Inventories at the beginning of the year - Work-in-progress",
          "amount": 1432.5
        },
        {
          "category": "Changes in Inventories Total",
          "amount": -190.65
        }
      ]
    },
    "FY_year2": {
      "list_changes_inventories": [
        {
          "category": "Inventories at the end of the year - Finished goods",
          "amount": 780.5
        },
        {
          "category": "Inventories at the end of the year - Work-in-progress",
          "amount": 1457.08
        },
        {
          "category": "Inventories at the beginning of the year - Finished goods",
          "amount": 922.87
        },
        {
          "category": "Inventories at the beginning of the year - Work-in-progress",
          "amount": 1180.05
        },
        {
          "category": "Changes in Inventories Total",
          "amount": -134.66
        }
      ]
    }
  },
  "employee_benefits": None,
  "other_expenses": None,
  "financial_costs": None
}



# Function to process any section dynamically
def process_section(section_name, section_data, fy1_key='FY_year1', fy2_key='FY_year2'):
    rows = [{'Particulars': section_name.replace('_', ' ').capitalize(), 'FY_year1': '', 'FY_year2': ''}]
    if section_data is None:
        return rows + [{'Particulars': 'Data not available', 'FY_year1': 0, 'FY_year2': 0}]

    fy1 = section_data.get(fy1_key, {})
    fy2 = section_data.get(fy2_key, {})

    # If it's a flat dict (e.g., revenue_from_operations)
    if isinstance(fy1, dict) and all(isinstance(v, (int, float)) for v in fy1.values()):
        keys = set(fy1.keys()) | set(fy2.keys())
        for key in keys:
            rows.append({
                'Particulars': key.replace('_', ' ').capitalize(),
                'FY_year1': fy1.get(key, 0),
                'FY_year2': fy2.get(key, 0)
            })
    else:
        # Assume list of dicts with 'category' and 'amount'
        list_key1 = [k for k in fy1 if isinstance(fy1[k], list)][0] if fy1 else ''
        list_key2 = [k for k in fy2 if isinstance(fy2[k], list)][0] if fy2 else ''
        fy1_items = {item['category']: item['amount'] for item in fy1.get(list_key1, [])}
        fy2_items = {item['category']: item['amount'] for item in fy2.get(list_key2, [])}
        all_categories = set(fy1_items.keys()) | set(fy2_items.keys())
        for category in all_categories:
            rows.append({
                'Particulars': category,
                'FY_year1': fy1_items.get(category, 0),
                'FY_year2': fy2_items.get(category, 0)
            })
    return rows


# Convert full JSON into rows
all_rows = []
for section_name, section_data in data.items():
    all_rows.extend(process_section(section_name, section_data))

# Convert to DataFrame
df = pd.DataFrame(all_rows)

# Save to Excel
excel_path = "Annual_report_23_24.xlsx"
df.to_excel(excel_path, index=False)
