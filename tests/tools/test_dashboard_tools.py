# ruff: noqa: S101
"""Tests for dashboard creation, deletion, and shared-query graphs."""

import json

import pytest
import responses as rsps_lib

from tests.conftest import TEST_BASE_URL
from mcp_devops.tools.dashboard_tools import (
    add_dashboard_widget,
    add_query_graph,
    create_dashboard_graph,
    create_dashboard,
    create_shared_query,
    delete_dashboard,
    delete_dashboard_graph,
    delete_shared_query,
    list_dashboard_widget_types,
    update_dashboard_graph,
    update_shared_query,
)

create_dashboard = create_dashboard.fn
delete_dashboard = delete_dashboard.fn
add_query_graph = add_query_graph.fn
add_dashboard_widget = add_dashboard_widget.fn
list_dashboard_widget_types = list_dashboard_widget_types.fn
create_shared_query = create_shared_query.fn
update_shared_query = update_shared_query.fn
delete_shared_query = delete_shared_query.fn
create_dashboard_graph = create_dashboard_graph.fn
update_dashboard_graph = update_dashboard_graph.fn
delete_dashboard_graph = delete_dashboard_graph.fn

DASHBOARD_ID = "f3b1c17c-42e1-40ee-91b5-6c575dc4cc2a"


@pytest.fixture()
def token_auth(monkeypatch):
    monkeypatch.setenv("DEVOPS_TOKEN", "test-token")


@pytest.fixture()
def dashboard_url(monkeypatch):
    monkeypatch.setattr(
        "mcp_devops.tools.dashboard_tools.devops_api_url", TEST_BASE_URL
    )
    return TEST_BASE_URL


@rsps_lib.activate
def test_create_dashboard_uses_project_dashboard_endpoint(dashboard_url, token_auth):
    url = f"{TEST_BASE_URL}/_apis/dashboard/dashboards?api-version=7.1-preview.3"
    rsps_lib.add(
        rsps_lib.POST, url, json={"id": DASHBOARD_ID, "name": "Delivery"}, status=200
    )

    result = create_dashboard(
        "Delivery", description="Delivery status", refresh_interval=15
    )

    assert result["id"] == DASHBOARD_ID
    assert json.loads(rsps_lib.calls[0].request.body) == {
        "name": "Delivery",
        "description": "Delivery status",
        "refreshInterval": 15,
    }


@rsps_lib.activate
def test_delete_dashboard_uses_team_scoped_endpoint(dashboard_url, token_auth):
    url = (
        f"{TEST_BASE_URL}/Platform%20Team/_apis/dashboard/dashboards/{DASHBOARD_ID}"
        "?api-version=7.1-preview.3"
    )
    rsps_lib.add(rsps_lib.DELETE, url, status=204)

    assert delete_dashboard(DASHBOARD_ID, team="Platform Team") == {
        "deleted": True,
        "dashboardId": DASHBOARD_ID,
    }
    assert rsps_lib.calls[0].request.url == url


@rsps_lib.activate
def test_add_query_graph_creates_shared_query_then_widget(dashboard_url, token_auth):
    contribution_id = "server.widgets.ChartForWorkItems"
    metadata_url = (
        f"{TEST_BASE_URL}/_apis/dashboard/widgettypes/{contribution_id}"
        "?api-version=7.1-preview.1"
    )
    query_url = f"{TEST_BASE_URL}/_apis/wit/queries/Shared%20Queries?api-version=7.1"
    widget_url = f"{TEST_BASE_URL}/_apis/dashboard/dashboards/{DASHBOARD_ID}/widgets?api-version=7.1-preview.2"
    rsps_lib.add(
        rsps_lib.GET,
        metadata_url,
        json={"widgetMetadata": {"contributionId": contribution_id, "isEnabled": True}},
        status=200,
    )
    rsps_lib.add(
        rsps_lib.POST,
        query_url,
        json={
            "id": "query-123",
            "name": "Open bugs",
            "path": "Shared Queries/Open bugs",
        },
        status=200,
    )
    rsps_lib.add(rsps_lib.POST, widget_url, json={"id": "widget-456"}, status=200)

    result = add_query_graph(
        DASHBOARD_ID,
        contribution_id,
        "Open bugs",
        "SELECT [System.Id], [System.State] FROM WorkItems WHERE [System.WorkItemType] = 'Bug'",
        chart_type="pie",
    )

    assert result["query"]["path"] == "Shared Queries/Open bugs"
    assert result["widget"]["id"] == "widget-456"
    assert json.loads(rsps_lib.calls[1].request.body)["name"] == "Open bugs"
    widget_payload = json.loads(rsps_lib.calls[3].request.body)
    assert widget_payload["contributionId"] == contribution_id
    assert json.loads(widget_payload["settings"]) == {
        "scope": "WorkitemTracking.Queries",
        "groupKey": "query-123",
        "title": "Open bugs",
        "chartType": "PieChart",
        "transformOptions": {
            "filter": "query-123",
            "groupBy": "System.State",
            "orderBy": {"direction": "descending", "propertyName": "value"},
            "measure": {"aggregation": "count", "propertyName": ""},
            "historyRange": None,
            "groupByTags": False,
        },
        "userColors": [],
        "lastArtifactName": "Open bugs",
    }


def test_add_query_graph_rejects_non_flat_list_query():
    with pytest.raises(ValueError, match="flat-list"):
        add_query_graph(
            DASHBOARD_ID,
            "server.widgets.ChartForWorkItems",
            "Linked",
            "SELECT [System.Id] FROM WorkItemLinks",
        )


@rsps_lib.activate
def test_list_and_add_widget_use_server_contribution_id(dashboard_url, token_auth):
    contribution_id = "company.widgets.ReleaseHealth"
    types_url = f"{TEST_BASE_URL}/_apis/dashboard/widgettypes?$scope=project_Team&api-version=7.1-preview.1"
    metadata_url = (
        f"{TEST_BASE_URL}/_apis/dashboard/widgettypes/{contribution_id}"
        "?api-version=7.1-preview.1"
    )
    widget_url = f"{TEST_BASE_URL}/_apis/dashboard/dashboards/{DASHBOARD_ID}/widgets?api-version=7.1-preview.2"
    rsps_lib.add(
        rsps_lib.GET,
        types_url,
        json={"widgetTypes": [{"contributionId": contribution_id}]},
        status=200,
    )
    rsps_lib.add(
        rsps_lib.GET,
        metadata_url,
        json={"widgetMetadata": {"contributionId": contribution_id}},
        status=200,
    )
    rsps_lib.add(rsps_lib.POST, widget_url, json={"id": "widget-789"}, status=200)

    assert (
        list_dashboard_widget_types()["widgetTypes"][0]["contributionId"]
        == contribution_id
    )
    result = add_dashboard_widget(
        DASHBOARD_ID, contribution_id, "Release health", settings={"pipeline": 7}
    )

    assert result["id"] == "widget-789"
    payload = json.loads(rsps_lib.calls[2].request.body)
    assert payload["contributionId"] == contribution_id
    assert json.loads(payload["settings"]) == {"pipeline": 7}


@rsps_lib.activate
def test_shared_query_lifecycle(dashboard_url, token_auth):
    query_id = "query-123"
    shared_url = f"{TEST_BASE_URL}/_apis/wit/queries/Shared%20Queries?api-version=7.1"
    query_url = f"{TEST_BASE_URL}/_apis/wit/queries/{query_id}?api-version=7.1"
    rsps_lib.add(
        rsps_lib.POST,
        shared_url,
        json={"id": query_id, "name": "Open bugs"},
        status=200,
    )
    rsps_lib.add(
        rsps_lib.PATCH,
        query_url,
        json={"id": query_id, "name": "Active bugs"},
        status=200,
    )
    rsps_lib.add(rsps_lib.DELETE, query_url, status=204)

    created = create_shared_query("Open bugs", "SELECT [System.Id] FROM WorkItems")
    updated = update_shared_query(query_id, name="Active bugs")
    deleted = delete_shared_query(query_id)

    assert created["id"] == query_id
    assert updated["name"] == "Active bugs"
    assert deleted == {"deleted": True, "queryId": query_id}
    assert json.loads(rsps_lib.calls[1].request.body) == {"name": "Active bugs"}


@rsps_lib.activate
def test_graph_lifecycle(dashboard_url, token_auth):
    contribution_id = "server.widgets.ChartForWorkItems"
    widget_id = "widget-456"
    metadata_url = (
        f"{TEST_BASE_URL}/_apis/dashboard/widgettypes/{contribution_id}"
        "?api-version=7.1-preview.1"
    )
    widgets_url = f"{TEST_BASE_URL}/_apis/dashboard/dashboards/{DASHBOARD_ID}/widgets?api-version=7.1-preview.2"
    widget_url = (
        f"{TEST_BASE_URL}/_apis/dashboard/dashboards/{DASHBOARD_ID}/widgets/{widget_id}"
        "?api-version=7.1-preview.2"
    )
    rsps_lib.add(
        rsps_lib.GET,
        metadata_url,
        json={"widgetMetadata": {"contributionId": contribution_id}},
        status=200,
    )
    rsps_lib.add(rsps_lib.POST, widgets_url, json={"id": widget_id}, status=200)
    rsps_lib.add(
        rsps_lib.PATCH,
        widget_url,
        json={"id": widget_id, "name": "Bug status"},
        status=200,
    )
    rsps_lib.add(rsps_lib.DELETE, widget_url, status=204)

    created = create_dashboard_graph(
        DASHBOARD_ID, contribution_id, "query-123", "Open bugs"
    )
    updated = update_dashboard_graph(DASHBOARD_ID, widget_id, name="Bug status", row=2)
    deleted = delete_dashboard_graph(DASHBOARD_ID, widget_id)

    assert created["id"] == widget_id
    assert updated["name"] == "Bug status"
    assert deleted == {
        "deleted": True,
        "dashboardId": DASHBOARD_ID,
        "widgetId": widget_id,
    }
    create_payload = json.loads(rsps_lib.calls[1].request.body)
    assert json.loads(create_payload["settings"]) == {
        "scope": "WorkitemTracking.Queries",
        "groupKey": "query-123",
        "title": "Open bugs",
        "chartType": "BarChart",
        "transformOptions": {
            "filter": "query-123",
            "groupBy": "System.State",
            "orderBy": {"direction": "descending", "propertyName": "value"},
            "measure": {"aggregation": "count", "propertyName": ""},
            "historyRange": None,
            "groupByTags": False,
        },
        "userColors": [],
        "lastArtifactName": "Open bugs",
    }
    assert json.loads(rsps_lib.calls[2].request.body) == {
        "name": "Bug status",
        "position": {"row": 2},
    }


@rsps_lib.activate
def test_create_dashboard_graph_uses_wit_chart_settings(dashboard_url, token_auth):
    contribution_id = "server.widgets.ChartForWorkItems"
    metadata_url = (
        f"{TEST_BASE_URL}/_apis/dashboard/widgettypes/{contribution_id}"
        "?api-version=7.1-preview.1"
    )
    widget_url = f"{TEST_BASE_URL}/_apis/dashboard/dashboards/{DASHBOARD_ID}/widgets?api-version=7.1-preview.2"
    rsps_lib.add(
        rsps_lib.GET,
        metadata_url,
        json={"widgetMetadata": {"contributionId": contribution_id}},
        status=200,
    )
    rsps_lib.add(rsps_lib.POST, widget_url, json={"id": "widget-456"}, status=200)

    create_dashboard_graph(
        DASHBOARD_ID,
        contribution_id,
        "query-123",
        "Bugs by Assignee",
        chart_type="column",
        group_by="System.AssignedTo",
    )

    payload = json.loads(rsps_lib.calls[1].request.body)
    settings = json.loads(payload["settings"])
    assert settings["chartType"] == "ColumnChart"
    assert settings["groupKey"] == "query-123"
    assert settings["transformOptions"]["filter"] == "query-123"
    assert settings["transformOptions"]["groupBy"] == "System.AssignedTo"
    assert settings["lastArtifactName"] == "Bugs by Assignee"
