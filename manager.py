"""
Description: manager for adding, deleting and getting a table from supabase
"""

from database import supabase


# --- ADD FUNCTIONS ---

def add_class(name_of_class):
    """Creates a new class using the 'class_name' column."""
    try:
        # UPDATED: Key matches your DB column 'class_name'
        data = {"class_name": name_of_class}

        response = supabase.table("class").insert(data).execute()

        # We access [0] because .data returns a list of inserted rows
        new_class = response.data[0]
        print(f"Added Class: {new_class['class_name']} (ID: {new_class['id']})")
        return new_class['id']
    except Exception as e:
        print(f"Error adding class: {e}")
        return None


def add_teacher(full_name, password):
    """Creates a new teacher in the 'teacher' (singular) table."""
    try:
        data = {"full_name": full_name, "password": password}

        response = supabase.table("teacher").insert(data).execute()

        print(f"Added Teacher: {response.data[0]['full_name']}")
    except Exception as e:
        print(f"Error adding teacher: {e}")


def add_student(full_name, scratch_link, grade, grade_desc, class_id=None):
    """Creates a new student."""
    try:
        data = {
            "full_name": full_name,
            "class_id": class_id,
            "scratch_link": scratch_link,
            "grade": grade,
            "grade_description": grade_desc
        }
        response = supabase.table("students").insert(data).execute()
        print(f"Added Student: {response.data[0]['full_name']}")
    except Exception as e:
        print(f"Error adding student: {e}")


# --- DELETE FUNCTIONS ---

def delete_student(student_id):
    """Deletes a student by their ID."""
    try:
        response = supabase.table("students").delete().eq("id", student_id).execute()

        if response.data:
            print(f"Deleted Student: {response.data[0]['full_name']} (ID: {student_id})")
        else:
            print(f"Student ID {student_id} not found.")

    except Exception as e:
        print(f"Error deleting student: {e}")


def delete_teacher(teacher_id):
    """Deletes a teacher by their ID."""
    try:
        response = supabase.table("teacher").delete().eq("id", teacher_id).execute()

        if response.data:
            print(f"Deleted Teacher: {response.data[0]['full_name']}")
        else:
            print(f"Teacher ID {teacher_id} not found.")

    except Exception as e:
        print(f"Error deleting teacher: {e}")


def delete_class(class_id):
    """Deletes a class by ID. WARNING: Fails if students are still in this class."""
    try:
        response = supabase.table("class").delete().eq("id", class_id).execute()

        if response.data:
            print(f"Deleted Class ID: {class_id}")
        else:
            print(f"Class ID {class_id} not found.")

    except Exception as e:
        print(f"Error deleting class: {e}, You probably need to remove students from this class first!")


# --- GET FUNCTIONS ---

def get_all_data(table_name):
    """Generic function to fetch all rows from any table."""
    try:
        response = supabase.table(table_name).select("*").execute()
        return response.data
    except Exception as e:
        print(f"Error fetching {table_name}: {e}")
        return []
