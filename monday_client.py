import requests
import json
import time

class MondayClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.api_url = "https://api.monday.com/v2"
        self.headers = {
            "Authorization": api_key,
            "Content-Type": "application/json",
            "API-Version": "2023-10"
        }

    def _execute_query(self, query: str, variables: dict = None) -> dict:
        payload = {"query": query}
        if variables:
            payload["variables"] = variables
            
        response = requests.post(self.api_url, json=payload, headers=self.headers)
        if response.status_code == 200:
            data = response.json()
            if "errors" in data:
                raise Exception(f"Monday.com API error: {json.dumps(data['errors'], indent=2)}")
            return data.get("data", {})
        else:
            raise Exception(f"HTTP error {response.status_code}: {response.text}")

    def fetch_board_data(self, board_id: str) -> dict:
        """
        Fetches the board metadata columns and paginates through all items.
        Returns a dictionary with 'name', 'columns' (metadata), and 'rows' (list of cleaned dictionaries).
        """
        # 1. Fetch Board Name, Columns, and First Page of Items
        initial_query = """
        query ($boardId: [ID!]) {
          boards(ids: $boardId) {
            name
            columns {
              id
              title
              type
            }
            items_page(limit: 100) {
              cursor
              items {
                id
                name
                column_values {
                  id
                  text
                  value
                }
              }
            }
          }
        }
        """
        
        data = self._execute_query(initial_query, {"boardId": [board_id]})
        if not data.get("boards"):
            raise Exception(f"Board with ID {board_id} not found or inaccessible.")
            
        board_data = data["boards"][0]
        board_name = board_data["name"]
        
        # Create a mapping of column ID -> title & type
        columns_meta = {
            col["id"]: {"title": col["title"], "type": col["type"]}
            for col in board_data["columns"]
        }
        
        raw_items = board_data["items_page"]["items"]
        cursor = board_data["items_page"]["cursor"]
        
        # 2. Paginate using cursor if next pages exist
        pagination_query = """
        query ($cursor: String!) {
          next_items_page(cursor: $cursor, limit: 100) {
            cursor
            items {
              id
              name
              column_values {
                id
                text
                value
              }
            }
          }
        }
        """
        
        page_num = 1
        while cursor:
            # Respect rate limits and complexity budgets
            time.sleep(0.1)
            page_data = self._execute_query(pagination_query, {"cursor": cursor})
            next_page = page_data.get("next_items_page", {})
            raw_items.extend(next_page.get("items", []))
            cursor = next_page.get("cursor")
            page_num += 1
            
        # 3. Format row data for Pandas processing
        # Map raw column values using the column title as the key
        rows = []
        for item in raw_items:
            row_dict = {
                "item_id": item["id"],
                "item_name": item["name"]
            }
            
            for val in item["column_values"]:
                col_id = val["id"]
                if col_id in columns_meta:
                    col_title = columns_meta[col_id]["title"]
                    # We store both the text (display value) and the raw value
                    row_dict[col_title] = val["text"]
            
            rows.append(row_dict)
            
        return {
            "board_name": board_name,
            "columns": columns_meta,
            "rows": rows
        }
