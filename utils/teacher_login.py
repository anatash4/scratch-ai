# utils/teacher_login.py
from .database import supabase   # נקודה = מתוך אותה חבילה (utils)


# --- LOGIN FUNCTION ---
def check_teacher_login(input_name, input_password):
    """
    Verifies if a teacher exists with this Name and Password.
    Returns the teacher's ID and Name if successful.
    """
    try:
        # 1. Search for the user by Name
        response = (
            supabase
            .table("teacher")
            .select("*")
            .eq("full_name", input_name)
            .execute()
        )
        users_found = response.data

        if not users_found:
            print("⚠️ User not found.")
            return None

        # 2. Check the password
        teacher = users_found[0]

        if teacher["password"] == input_password:
            print(f"✅ Success! Welcome {teacher['full_name']}")
            return teacher  # Returns the whole dictionary
        else:
            print("❌ Incorrect password.")
            return None

    except Exception as e:
        print(f"❌ Login error: {e}")
        return None
