from typing import Any

from database import supabase


def login_teacher() -> Any | None:
    """
    Asks for input, checks Supabase, and returns the logged-in teacher data.
    """
    print("\n🔐 --- TEACHER LOGIN ---")

    name_input = input("Enter Full Name: ").strip()
    pass_input = input("Enter Password: ").strip()

    print(f"Checking database for '{name_input}'...")

    try:
        # 2. Query Supabase: Find a teacher with this name
        response = supabase.table("teacher").select("*").eq("full_name", name_input).execute()

        # 3. Handle the results
        users_found = response.data

        if not users_found:
            print(" Login Failed: User does not exist.")
            return None

        # Get the first match
        teacher = users_found[0]

        # 4. Verify Password
        if teacher['password'] == pass_input:
            print(f"Login Successful! Welcome back, {teacher['full_name']}.")
            return teacher  # Returns the full teacher dictionary (id, name, etc.)
        else:
            print("Login Failed: Wrong password.")
            return None

    except Exception as e:
        print(f"System Error: {e}")
        return None


if __name__ == "__main__":
    current_user = login_teacher()

    if current_user:
        print("\n--- DASHBOARD ---")
        print(f"Logged in as ID: {current_user['id']}")
