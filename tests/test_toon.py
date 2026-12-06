from __future__ import annotations

from deco_doctor.toon import Json, encode


def test_spec_uniform_array_example() -> None:
    # The canonical example from the TOON specification.
    data: dict[str, Json] = {
        "users": [
            {"id": 1, "name": "Alice", "role": "admin"},
            {"id": 2, "name": "Bob", "role": "user"},
        ]
    }
    assert encode(data) == "users[2]{id,name,role}:\n  1,Alice,admin\n  2,Bob,user"


def test_scalars_and_nulls() -> None:
    data: dict[str, Json] = {"a": 1, "b": True, "c": None, "d": "x"}
    assert encode(data) == "a: 1\nb: true\nc: null\nd: x"


def test_quoting_of_special_values() -> None:
    data: dict[str, Json] = {"name": "a,b", "lit": "true", "num": "42"}
    assert encode(data) == 'name: "a,b"\nlit: "true"\nnum: "42"'


def test_empty_array() -> None:
    assert encode({"xs": []}) == "xs[0]:"


def test_inline_primitive_array() -> None:
    data: dict[str, Json] = {"xs": [1, 2, 3]}
    assert encode(data) == "xs[3]: 1,2,3"


def test_nested_object() -> None:
    data: dict[str, Json] = {"outer": {"inner": 1}}
    assert encode(data) == "outer:\n  inner: 1"
