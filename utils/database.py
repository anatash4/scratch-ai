import os
from dotenv import load_dotenv
from supabase import create_client, Client

# Load environment variables - for security purposes
load_dotenv()

url = os.environ.get("SUPABASE_URL")
key = os.environ.get("SUPABASE_KEY")

if not url or not key:
    raise ValueError("Database Error: Missing SUPABASE_URL or SUPABASE_KEY in .env file")

# Initialize the client
supabase: Client = create_client(url, key)

print("System: Database connection established.")