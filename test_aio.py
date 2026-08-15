import asyncio
from dotenv import load_dotenv
load_dotenv()
from lookup import fetch_api, route_lookup

async def main():
    try:
        endpoint, params, name, method = route_lookup("vnum", "MH12DE1433")
        print("Routed:", endpoint, params, name, method)
        data = await fetch_api(endpoint, params, method)
        print("Data:", data)
    except Exception as e:
        print("Exception:", e)

asyncio.run(main())
