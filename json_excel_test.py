import openpyxl
from openpyxl.styles import Font


def json_to_excel():

    data = {"revenue_from_operations": {
            "FY_year1": {
              "domestic_sales": 32482.77,
              "export_sales": 1843.5,
              "total_domestic_sales": 32482.77,
              "total_export_sales": 1843.5,
              "deduction": 274.79
            },
            "FY_year2": {
              "domestic_sales": 30763.05,
              "export_sales": 1547.28,
              "total_domestic_sales": 30763.05,
              "total_export_sales": 1547.28,
              "deduction": 132.61
            }
          },
          "other_income": {
            "FY_year1": {
              "interest_income": 37716000,
              "dividend_income": 0,
              "profit_sale_assets_investments": 1509000,
              "one_time_income": 0,
              "other_non_operating_income": 24572000
            },
            "FY_year2": {
              "interest_income": 46795000,
              "dividend_income": 20000,
              "profit_sale_assets_investments": 2843000,
              "one_time_income": 0,
              "other_non_operating_income": 34035000
            }
          },
          "cost_of_raw_materials": {
            "FY_year1": {
              "cost_of_raw_materials": 2513704000,
              "imported": 0,
              "indigenous": 2513704000
            },
            "FY_year2": {
              "cost_of_raw_materials": 2512496000,
              "imported": 0,
              "indigenous": 2512496000
            }
          },
          "changes_inventories": {
            "FY_year1": {
              "opening_work_in_progress": 114.15,
              "closing_work_in_progress": 180.65,
              "opening_finished_goods": 479.77,
              "closing_finished_goods": 922.87,
              "opening_stock_in_trade": 0,
              "closing_stock_in_trade": 0
            },
            "FY_year2": {
              "opening_work_in_progress": 148.78,
              "closing_work_in_progress": 145.08,
              "opening_finished_goods": 922.87,
              "closing_finished_goods": 788.5,
              "opening_stock_in_trade": 0,
              "closing_stock_in_trade": 0
            }
          },
          "depreciation_amortization": {
            "FY_year1": {
              "depreciation_amortization": 91003000
            },
            "FY_year2": {
              "depreciation_amortization": 85790000
            }
          },
          "employee_benefits": {
            "FY_year1": {
              "salary": 1894550000,
              "wages": 0,
              "employee_benefits_expenses": 2241920000
            },
            "FY_year2": {
              "salary": 1873860000,
              "wages": 0,
              "employee_benefits_expenses": 2185210000
            }
          },
          "other_expenses": {
            "FY_year1": {
              "manufacturing_and_operating_costs": 10427400,
              "power_and_fuel": 4771600,
              "labour_charges": 10801400,
              "technical_consulting_charges": 1050400,
              "rent": 328100,
              "repair_and_maintenance": 1606200,
              "amc_charges": 0,
              "lease_hire_charges": 0,
              "sales_and_administration": 3547800,
              "travel": 1079800,
              "printing_and_stationary": 248800,
              "other_operating_expenses": 0,
              "interest_expenses": 0,
              "loss_sale_assets_investments": 218900,
              "one_time_expense": 0,
              "goodwill_amortization": 0,
              "bad_debts_written_off": 197400,
              "provisions": 146200,
              "other_non_operating_expenses": 0
            },
            "FY_year2": {
              "manufacturing_and_operating_costs": 9541800,
              "power_and_fuel": 5282100,
              "labour_charges": 11900500,
              "technical_consulting_charges": 1941500,
              "rent": 3055800,
              "repair_and_maintenance": 1475600,
              "amc_charges": 0,
              "lease_hire_charges": 0,
              "sales_and_administration": 4503400,
              "travel": 1340300,
              "printing_and_stationary": 246400,
              "other_operating_expenses": 728900,
              "interest_expenses": 0,
              "loss_sale_assets_investments": 0,
              "one_time_expense": 0,
              "goodwill_amortization": 0,
              "bad_debts_written_off": 0,
              "provisions": 76000,
              "other_non_operating_expenses": 0
            }
          },
          "financial_costs": {
            "FY_year1": {
              "finance_costs": 67750000,
              "other_finance_costs": 0
            },
            "FY_year2": {
              "finance_costs": 77605000,
              "other_finance_costs": 0
            }
          }
        }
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
        wb.save("financial_data.xlsx")
    else:
        print("No data available")

json_to_excel()