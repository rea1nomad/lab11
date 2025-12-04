import psycopg2

def connect_db():
    try:
        return psycopg2.connect(
            host="localhost",
            database="phonebook_db",
            user="postgres",
            password="123456",
            port="5432"
        )
    except Exception as e:
        print(f"Ошибка подключения: {e}")
        return None

def create_procedures():
    conn = connect_db()
    if not conn:
        return
    
    try:
        cur = conn.cursor()
        
        cur.execute("""
            CREATE OR REPLACE FUNCTION search_by_pattern(pattern TEXT)
            RETURNS TABLE(id INTEGER, first_name VARCHAR, last_name VARCHAR, phone VARCHAR) 
            AS $$
            BEGIN
                RETURN QUERY
                SELECT phonebook.id, phonebook.first_name, phonebook.last_name, phonebook.phone
                FROM phonebook
                WHERE phonebook.first_name ILIKE '%' || pattern || '%'
                    OR phonebook.last_name ILIKE '%' || pattern || '%'
                    OR phonebook.phone ILIKE '%' || pattern || '%';
            END;
            $$ LANGUAGE plpgsql;
        """)
        
        cur.execute("""
            CREATE OR REPLACE FUNCTION add_new_user(
                in_first_name VARCHAR,
                in_last_name VARCHAR,
                in_phone VARCHAR
            )
            RETURNS VOID
            AS $$
            BEGIN
                INSERT INTO phonebook (first_name, last_name, phone)
                VALUES (in_first_name, in_last_name, in_phone);
            END;
            $$ LANGUAGE plpgsql;
        """)
        
        cur.execute("""
            CREATE OR REPLACE FUNCTION update_existing_user(
                in_phone VARCHAR,
                new_first_name VARCHAR,
                new_last_name VARCHAR
            )
            RETURNS VOID
            AS $$
            BEGIN
                UPDATE phonebook 
                SET first_name = new_first_name,
                    last_name = new_last_name
                WHERE phone = in_phone;
            END;
            $$ LANGUAGE plpgsql;
        """)
        
        cur.execute("""
            CREATE OR REPLACE FUNCTION add_many_users()
            RETURNS VOID
            AS $$
            DECLARE
                users TEXT[][] := ARRAY[
                    ['Анна', 'Иванова', '79101111111'],
                    ['Борис', 'Петров', '79202222222'],
                    ['Оля', 'Сидорова', 'abc'],
                    ['Дмитрий', '', '7930'],
                    ['Елена', 'Кузнецова', '79404444444']
                ];
                user_record TEXT[];
                phone_pattern TEXT := '^[0-9]{10,15}$';
            BEGIN
                FOREACH user_record SLICE 1 IN ARRAY users
                LOOP
                    IF user_record[3] ~ phone_pattern THEN
                        IF NOT EXISTS (SELECT 1 FROM phonebook WHERE phone = user_record[3]) THEN
                            INSERT INTO phonebook (first_name, last_name, phone)
                            VALUES (user_record[1], user_record[2], user_record[3]);
                        END IF;
                    END IF;
                END LOOP;
            END;
            $$ LANGUAGE plpgsql;
        """)
        
        cur.execute("""
            CREATE OR REPLACE FUNCTION get_users_paginated(
                page_limit INTEGER DEFAULT 10,
                page_offset INTEGER DEFAULT 0
            )
            RETURNS TABLE(id INTEGER, first_name VARCHAR, last_name VARCHAR, phone VARCHAR) 
            AS $$
            BEGIN
                RETURN QUERY
                SELECT * FROM phonebook
                ORDER BY first_name, last_name
                LIMIT page_limit
                OFFSET page_offset;
            END;
            $$ LANGUAGE plpgsql;
        """)
        
        cur.execute("""
            CREATE OR REPLACE FUNCTION delete_user_by_name_or_phone(search_text VARCHAR)
            RETURNS VOID
            AS $$
            BEGIN
                DELETE FROM phonebook 
                WHERE first_name = search_text 
                   OR phone = search_text;
            END;
            $$ LANGUAGE plpgsql;
        """)
        
        conn.commit()
        print("Все функции созданы!")
        
    except Exception as e:
        print(f"Ошибка: {e}")
        conn.rollback()
    finally:
        cur.close()
        conn.close()

def search_by_pattern(pattern):
    conn = connect_db()
    if not conn:
        return
    
    try:
        cur = conn.cursor()
        cur.callproc('search_by_pattern', [pattern])
        results = cur.fetchall()
        
        print(f"Результаты поиска '{pattern}':")
        if results:
            for row in results:
                print(f"ID: {row[0]}, Имя: {row[1]}, Фамилия: {row[2]}, Телефон: {row[3]}")
        else:
            print("Ничего не найдено")
            
    except Exception as e:
        print(f"Ошибка: {e}")
    finally:
        cur.close()
        conn.close()

def add_new_user():
    first_name = input("Введите имя: ")
    last_name = input("Введите фамилию (Enter чтобы пропустить): ")
    phone = input("Введите телефон: ")
    
    conn = connect_db()
    if not conn:
        return
    
    try:
        cur = conn.cursor()
        
        cur.execute("SELECT * FROM phonebook WHERE phone = %s", (phone,))
        existing = cur.fetchone()
        
        if existing:
            print(f"Ошибка: телефон {phone} уже существует")
            return
        
        if last_name.strip():
            cur.execute("SELECT add_new_user(%s, %s, %s)", (first_name, last_name, phone))
        else:
            cur.execute("SELECT add_new_user(%s, NULL, %s)", (first_name, phone))
        
        conn.commit()
        print("Контакт добавлен!")
        
    except Exception as e:
        print(f"Ошибка: {e}")
        conn.rollback()
    finally:
        cur.close()
        conn.close()

def update_existing_user():
    phone = input("Введите телефон для обновления: ")
    
    conn = connect_db()
    if not conn:
        return
    
    try:
        cur = conn.cursor()
        
        cur.execute("SELECT * FROM phonebook WHERE phone = %s", (phone,))
        existing = cur.fetchone()
        
        if not existing:
            print(f"Ошибка: контакт с телефоном {phone} не найден")
            return
        
        print(f"Текущие данные: {existing[1]} {existing[2]}")
        
        new_first_name = input("Введите новое имя: ")
        new_last_name = input("Введите новую фамилию: ")
        
        if not new_first_name.strip():
            new_first_name = existing[1]
        if not new_last_name.strip():
            new_last_name = existing[2]
        
        cur.execute("SELECT update_existing_user(%s, %s, %s)", (phone, new_first_name, new_last_name))
        conn.commit()
        print("Контакт обновлен!")
        
    except Exception as e:
        print(f"Ошибка: {e}")
        conn.rollback()
    finally:
        cur.close()
        conn.close()

def add_many_users():
    conn = connect_db()
    if not conn:
        return
    
    try:
        cur = conn.cursor()
        cur.execute("SELECT add_many_users()")
        conn.commit()
        print("Тестовые пользователи обработаны!")
        
        cur.execute("SELECT * FROM phonebook")
        all_users = cur.fetchall()
        
        print("\nВсе контакты в базе:")
        for user in all_users:
            print(f"Имя: {user[1]}, Фамилия: {user[2]}, Телефон: {user[3]}")
        
    except Exception as e:
        print(f"Ошибка: {e}")
    finally:
        cur.close()
        conn.close()

def show_paginated():
    limit = input("Сколько записей на странице: ")
    limit = int(limit) if limit.isdigit() else 5
    page = 0
    
    while True:
        offset = page * limit
        
        conn = connect_db()
        if not conn:
            return
        
        try:
            cur = conn.cursor()
            cur.callproc('get_users_paginated', [limit, offset])
            results = cur.fetchall()
            
            print(f"Страница {page + 1}:")
            if results:
                for row in results:
                    print(f"ID: {row[0]}, Имя: {row[1]}, Фамилия: {row[2]}, Телефон: {row[3]}")
            else:
                print("Больше нет записей")
                break
            
            print("1 - Следующая страница")
            print("2 - Предыдущая страница") 
            print("0 - Выход")
            
            choice = input("Выберите: ")
            
            if choice == "1":
                page += 1
            elif choice == "2" and page > 0:
                page -= 1
            elif choice == "0":
                break
                
        except Exception as e:
            print(f"Ошибка: {e}")
            break
        finally:
            cur.close()
            conn.close()

def delete_user():
    search_text = input("Введите имя ИЛИ телефон для удаления: ")
    
    conn = connect_db()
    if not conn:
        return
    
    try:
        cur = conn.cursor()
        cur.execute("SELECT delete_user_by_name_or_phone(%s)", (search_text,))
        conn.commit()
        print("Удаление выполнено")
        
    except Exception as e:
        print(f"Ошибка: {e}")
    finally:
        cur.close()
        conn.close()

def show_all():
    conn = connect_db()
    if not conn:
        return
    
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM phonebook ORDER BY first_name")
        results = cur.fetchall()
        
        print("Все контакты:")
        for row in results:
            print(f"ID: {row[0]}, Имя: {row[1]}, Фамилия: {row[2]}, Телефон: {row[3]}")
            
    except Exception as e:
        print(f"Ошибка: {e}")
    finally:
        cur.close()
        conn.close()

def main():
    create_procedures()
    
    while True:
        print("\nТелефонная книга (хранимые функции)")
        print("1. Поиск по паттерну")
        print("2. Добавить нового пользователя")
        print("3. Обновить существующего пользователя")
        print("4. Добавить несколько пользователей с проверкой")
        print("5. Просмотр с пагинацией")
        print("6. Удалить по имени или телефону")
        print("7. Показать все контакты")
        print("0. Выход")
        
        choice = input("Ваш выбор: ")
        
        if choice == "1":
            pattern = input("Введите часть имени, фамилии или телефона: ")
            search_by_pattern(pattern)
        elif choice == "2":
            add_new_user()
        elif choice == "3":
            update_existing_user()
        elif choice == "4":
            add_many_users()
        elif choice == "5":
            show_paginated()
        elif choice == "6":
            delete_user()
        elif choice == "7":
            show_all()
        elif choice == "0":
            print("До свидания!")
            break
        else:
            print("Неверный выбор!")

if __name__ == "__main__":
    main()