"""Tests for plato-room-server — routing, path params, middleware and room management."""
import pytest

from plato_room_server import Request, Response, Route, RoomServer


@pytest.fixture
def server():
    return RoomServer(host="127.0.0.1", port=9999)


def test_add_route_and_handle(server):
    server.add_route("GET", "/rooms", "list_rooms")
    response = server.handle(Request(method="GET", path="/rooms"))
    assert isinstance(response, Response)
    assert response.status == 200
    assert response.body["handler"] == "list_rooms"
    assert response.body["matched"] is True


def test_unknown_path_is_404(server):
    response = server.handle(Request(method="GET", path="/nope"))
    assert response.status == 404
    assert response.body["error"] == "Not found"


def test_method_mismatch_is_404(server):
    server.add_route("GET", "/rooms", "list_rooms")
    assert server.handle(Request(method="POST", path="/rooms")).status == 404


def test_path_parameters_match(server):
    server.add_route("GET", "/rooms/{room_id}", "get_room")
    response = server.handle(Request(method="GET", path="/rooms/abc123"))
    assert response.status == 200


def test_different_segment_count_is_404(server):
    server.add_route("GET", "/rooms/{room_id}", "get_room")
    assert server.handle(Request(method="GET", path="/rooms/abc/tiles")).status == 404


def test_literal_segment_must_match(server):
    server.add_route("GET", "/rooms/{room_id}/tiles", "list_tiles")
    assert server.handle(Request(method="GET", path="/rooms/abc/tiles")).status == 200
    assert server.handle(Request(method="GET", path="/rooms/abc/other")).status == 404


def test_route_middleware_runs(server):
    seen = []
    server.add_middleware("logger", lambda req: seen.append(req.path))
    server.add_route("GET", "/rooms", "list_rooms", middleware=["logger"])
    server.handle(Request(method="GET", path="/rooms"))
    assert seen == ["/rooms"]


def test_unknown_middleware_name_is_ignored(server):
    server.add_route("GET", "/rooms", "list_rooms", middleware=["missing"])
    assert server.handle(Request(method="GET", path="/rooms")).status == 200


def test_create_and_get_room(server):
    room = server.create_room("room1", name="First")
    assert room["id"] == "room1"
    assert room["name"] == "First"
    assert room["tiles"] == 0
    assert server.get_room("room1")["name"] == "First"


def test_create_room_defaults_name_to_id(server):
    assert server.create_room("room1")["name"] == "room1"


def test_get_unknown_room_returns_none(server):
    assert server.get_room("nope") is None


def test_list_rooms_filters_by_domain(server):
    server.create_room("room1", domain="a")
    server.create_room("room2", domain="b")
    assert len(server.list_rooms()) == 2
    assert [r["id"] for r in server.list_rooms(domain="a")] == ["room1"]


def test_delete_room(server):
    server.create_room("room1")
    assert server.delete_room("room1") is True
    assert server.delete_room("room1") is False


def test_recent_requests(server):
    server.add_route("GET", "/rooms", "list_rooms")
    server.handle(Request(method="GET", path="/rooms"))
    server.handle(Request(method="GET", path="/missing"))
    requests = server.recent_requests()
    assert len(requests) == 2
    assert requests[-1]["status"] == 404


def test_response_latency_is_recorded(server):
    server.add_route("GET", "/rooms", "list_rooms")
    assert server.handle(Request(method="GET", path="/rooms")).latency_ms >= 0


def test_route_dataclass_defaults():
    route = Route(method="GET", path="/x", handler="h")
    assert route.middleware == []


def test_stats(server):
    server.create_room("room1", domain="a")
    server.add_route("GET", "/rooms", "list_rooms")
    server.handle(Request(method="GET", path="/rooms"))
    stats = server.stats
    assert stats["rooms"] == 1
    assert stats["routes"] == 1
    assert stats["total_requests"] == 1
    assert stats["domains"] == {"a": 1}
