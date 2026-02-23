This Python script automates the extraction of specific financial data from PDF annual reports (specifically standalone Profit & Loss statements) using the OpenAI Assistants API with File Search. It parses complex financial tables into structured JSON format for further analysis or reporting.

Financial Data Extractor (OpenAI Assistants API)
This project provides a robust pipeline to convert unstructured PDF financial statements into structured JSON data. It uses PyMuPDF for local text extraction and OpenAI's file_search tool to query and analyze financial documents.

Key Features
Dual-Layer Extraction: Processes both raw PDFs and extracted text files for maximum accuracy.

Automated Vector Management: Automatically creates vector stores and uploads files using the OpenAI Beta API.

Intelligent Polling: Includes a custom "wait and retry" logic to handle asynchronous Assistant runs and prevent "active run" errors.

Smart Parsing: Converts currency units (e.g., Lakhs to absolute values) and handles comparative financial years (FY 2023 vs FY 2024).

Schema-Driven Output: Uses a function_schema.json to ensure the AI output strictly follows your required data structure.

Tech Stack
Language: Python 3.x

APIs: OpenAI Assistants API (v2), GPT-4o

Libraries: pymupdf (fitz), python-dotenv, openai

Prerequisites
An OpenAI API Key.

A .env file in the root directory:

Code snippet
OPENAI_API_KEY=your_api_key_here
A function_schema.json containing the tool definitions for JSON parsing.

Project Structure
main.py: The core logic for file processing and AI interaction.

function_schema.json: Defines the JSON structure for the financial items.

documents/: Folder containing the target PDF annual reports.

How It Works
File Vectorization: The script checks for a cached text version of the PDF. If missing, it uses PyMuPDF to create one, then uploads both to an OpenAI Vector Store.

Assistant Creation: Dynamically spins up a "Financial Analyst Assistant" equipped with the file_search tool.

Iterative Querying: * First, it extracts the high-level P&L statement.

Second, it identifies "Note Numbers" and deep-dives into specific line items (like Revenue or Other Expenses) for granular data.

Structured Output: Uses Chat Completions with tool-calling to transform the Assistant's conversational response into a clean Python dictionary/JSON.
