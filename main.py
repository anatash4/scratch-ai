import manager


def main():
    # 1. VIEW CURRENT STUDENTS
    print("--- Before Deletion ---")
    all_students = manager.get_all_data("students")
    print(all_students)

    # 2. DELETE A SPECIFIC STUDENT
    manager.delete_student(4)

    # 3. VERIFY
    print("\n--- After Deletion ---")
    print(manager.get_all_data("students"))

    # --- 1. ADD DATA ---

    # print("Adding Class...")
    # # This will now use the 'class_name' column
    # new_class_id = manager.add_class("Python 101")

    print("Adding Teacher...")
    # This will now write to the 'teacher' table
    manager.add_teacher("Amit Akerman", "12345")

    # print("Adding Students...")
    # manager.add_student("Dana Cohen", "https://scratch.mit.edu/1", 95, "Great job", new_class_id)
    # manager.add_student("Ron Weasley", "https://scratch.mit.edu/2", 80, "Needs work", None)

    # --- 2. VIEW DATA ---

    print("\n--- All Classes ---")
    classes = manager.get_all_data("class")
    print(classes)

    print("\n--- All Teachers ---")
    # UPDATED: Fetching from 'teacher' (singular)
    teachers = manager.get_all_data("teacher")
    print(teachers)

    print("\n--- All Students ---")
    students = manager.get_all_data("students")
    print(students)

if __name__ == "__main__":
    main()