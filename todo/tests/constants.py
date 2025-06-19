PROJECT_SERIALIZER_DATA = [
    (
        {"name": "Test Project"},
        {
            "id": "mocked-uuid",
            "name": "Test Project",
            "description": None,
            "logo_url": None,
            "created_at": "mocked-datetime",
            "updated_at": "mocked-datetime",
            "users": [],
        },
    ),
    (
        {
            "name": "Full Project",
            "description": "This is a full project",
            "logo_url": "http://example.com/logo.png",
        },
        {
            "id": "mocked-uuid",
            "name": "Full Project",
            "description": "This is a full project",
            "logo_url": "http://example.com/logo.png",
            "created_at": "mocked-datetime",
            "updated_at": "mocked-datetime",
            "users": [],
        },
    ),
]

ROLE_SERIALIZER_DATA = [
    (
        {"name": "Editor", "permissions": []},
        {"id": "mocked-uuid", "name": "Editor", "permissions": []},
    ),
    (
        {
            "name": "Admin",
            "permissions": ["mock-permission-id-1", "mock-permission-id-2"],
        },
        {
            "id": "mocked-uuid",
            "name": "Admin",
            "permissions": ["mock-permission-id-1", "mock-permission-id-2"],
        },
    ),
]

PROJECT_USER_CREATE_DATA = {
    "user": "mocked-user",
    "role": "mocked-role",
    "project": "mocked-project",
}
