from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)


def test_password_hashing():
    password = "Student@Example123"

    hashed_password = generate_password_hash(password)

    assert hashed_password != password
    assert check_password_hash(hashed_password, password)
    assert not check_password_hash(
        hashed_password, "WrongPassword"
    )

    print("Password hashing test: PASS")
    print("Correct password verification: PASS")
    print("Incorrect password rejection: PASS")


if __name__ == "__main__":
    test_password_hashing()