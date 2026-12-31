"""Dashboard files: names, edits, the XML envelope, read-only searches."""

from __future__ import annotations

import json
import re

import httpx
import pytest

from src.config import SplunkConfig

from src.pipeline import dashboards
from src.pipeline.args import parse
from src.pipeline.dashboards import EditError, Target, apply_changes
from src.pipeline.spl import NotAllowed, check_read_only
from src.splunk.client import SearchError, SplunkClient
from tests.pipeline_fakes import FakeSplunk, dashboard


def test_names_and_hashes_stay_what_they_were():
    # Builds saved before the pipeline moved to Python must keep their identity.
    assert Target.new("test2", "", "test").view_name == "test2--default--b1--28e0541d"
    assert Target.new("website-traffic", "ocean-glass", "demo-baseline").hash == "07f274fa"


def test_target_reads_its_own_path_back():
    t = Target.new("a-b", "ocean-glass", "demo")
    assert Target.from_file(t.json_path) == t
    assert Target.from_file("elsewhere/a--b--b1.json") is None
    assert Target.adopt("projects/demo/dashboards/kri-dashboard-v3.json").dashboard_name == "kri-dashboard-v3"


def test_next_build_counts_up_and_a_new_theme_starts_its_own_line(tmp_path):
    first = Target.new("a", "x", "demo")
    (tmp_path / "projects/demo/dashboards").mkdir(parents=True)
    (tmp_path / first.json_path).write_text("{}")
    assert first.next_build(tmp_path).build_seq == 2
    assert first.next_build(tmp_path, 7).build_seq == 7
    assert first.next_build(tmp_path, 1).build_seq == 2  # taken, so never written to
    other = first.next_build(tmp_path, theme="y")
    assert other.build_seq == 1 and other.hash != first.hash


def test_arguments_cannot_leave_the_projects_folder():
    assert parse("x --project ../../etc").project == "default"
    assert parse("x --theme ../../etc/passwd").theme == "passwd"
    assert parse("x --name 'a b' --theme none").theme == ""


def test_the_prompt_keeps_its_own_words():
    args = parse('Show "a --b" by day --project p --quick')
    assert args.text == 'Show "a --b" by day' and args.switches == {"quick"}
    args = parse("Traffic per day --name Web Traffic --project p")  # as the form sends it
    assert args.text == "Traffic per day" and args.flags["name"] == "Web Traffic"


def test_envelope_survives_hostile_text(tmp_path):
    d = dashboard(query='index=web "]]>" | stats count')
    d["title"] = "Errors & <Latency>"
    path = tmp_path / "d.json"
    dashboards.save(path, d)
    xml = dashboards.write_xml(path).read_text()
    assert "<label>Errors &amp; &lt;Latency&gt;</label>" in xml
    body = re.search(r"<!\[CDATA\[(.*?)\]\]>", xml, re.S)[1]
    assert json.loads(body) == d


def test_changes_are_all_or_nothing():
    d = dashboard()
    with pytest.raises(EditError):
        apply_changes(d, [{"op": "set", "path": "/title", "value": "x"}, {"op": "remove", "path": "/nope/a"}])
    assert d["title"] == "Web traffic"


def test_rename_follows_every_reference():
    d = dashboard()
    d["dataSources"]["ds_chain"] = {"type": "ds.chain", "options": {"extend": "ds_total", "query": "| head 1"}}
    out = apply_changes(d, [
        {"op": "rename", "path": "/dataSources/ds_total", "to": "ds_requests"},
        {"op": "rename", "path": "/visualizations/viz_total", "to": "viz_requests"},
        {"op": "rename", "path": "/inputs/input_time", "to": "input_range"},
    ])
    text = json.dumps(out)
    assert "ds_total" not in text and "viz_total" not in text and "input_time" not in text
    with pytest.raises(EditError):
        apply_changes(d, [{"op": "rename", "path": "/dataSources/ds_total", "to": "viz_total"}])


async def test_searches_run_with_chains_joined_and_tokens_filled():
    d = dashboard(query="index=web host=$host|s$")
    d["inputs"]["input_host"] = {"type": "input.dropdown", "options": {"token": "host", "defaultValue": "a b"}}
    d["dataSources"]["ds_top"] = {"type": "ds.chain", "options": {"extend": "ds_total", "query": "stats count"}}
    d["visualizations"]["viz_total"]["dataSources"]["primary"] = "ds_top"
    splunk = FakeSplunk()
    [check] = await dashboards.check_searches(splunk, d)
    assert check.query == 'index=web host="a b" | stats count' and check.panels == ("Total",)


@pytest.mark.parametrize("spl", [
    "index=a | delete", "index=a | outputlookup x.csv", "index=a [ search index=b | collect index=c ]",
    "| makeresults | SENDEMAIL to=a", "| savedsearch x", "| rest /services/storage/passwords",
    "index=a | map search=\"x\"",
    "| makeresults | append [| makeresults | ```x``` outputlookup z.csv]",
    'index=a foo\\"bar | outputlookup z.csv | eval z="a"',
    'index=a NOT zz\\"zz | map search="| makeresults" | eval z="a"',
    "| rest /servicesNS/-/-/admin/passwords", "| rest /servicesNS/-/-/storage//passwords",
    "| rest /servicesNS/-/-/stor%61ge/passwords", "| rest /servicesNS/-/-/data/inputs/http",
    "| makeresults | append [| rest /services/server/info]", "| from savedsearch:x", "index=a | newcommand",
])
async def test_searches_that_write_or_leak_are_refused(spl):
    with pytest.raises(NotAllowed):
        await check_read_only(FakeSplunk(), spl)


async def test_a_macro_cannot_hide_a_writing_command():
    class Macro(FakeSplunk):
        async def parse_commands(self, query):
            return [{"command": "search", "rawargs": "index=a"}, {"command": "outputlookup", "rawargs": "x.csv"}]

    with pytest.raises(NotAllowed):
        await check_read_only(Macro(), "`innocent`")


@pytest.mark.parametrize("spl", [
    "index=a | stats count as collect", 'index=a "a\\"b" | rex "(?<x>[a|b]+)"', "index=a [ search index=b | fields host ]",
    "index=a | foreach * [ eval x=1 ]", "| rest /servicesNS/-/-/saved/searches splunk_server=local | table title",
])
async def test_ordinary_searches_pass(spl):
    await check_read_only(FakeSplunk(), spl)


async def test_the_parser_is_told_not_to_run_subsearches():
    sent = {}

    def handler(request):
        sent.update(dict(httpx.QueryParams(request.content.decode())))
        return httpx.Response(200, json={"commands": []})

    splunk = SplunkClient(SplunkConfig(host="splunk.test"))
    splunk._client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="https://splunk.test")
    await splunk.parse_commands("index=a [search index=b]")
    assert sent["parse_only"] == "true"


async def test_a_dropped_parser_call_is_a_search_error():
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    splunk = SplunkClient(SplunkConfig(host="splunk.test"))
    splunk._client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="https://splunk.test")
    with pytest.raises(SearchError):
        await splunk.parse_commands("index=a")


async def test_searches_that_wait_for_a_choice_are_skipped_not_failed():
    d = dashboard(query="index=web host=$picked|s$ | stats count")
    [check] = await dashboards.check_searches(FakeSplunk(), d)
    assert check.skipped and not check.error and not check.has_data
    d["dataSources"]["ds_total"] = {"type": "ds.savedSearch", "options": {"ref": "x"}}
    [check] = await dashboards.check_searches(FakeSplunk(), d)
    assert "saved search" in check.skipped


async def test_defaults_keep_their_letters():
    d = dashboard(query="index=web city=$city|s$")
    d["inputs"]["input_city"] = {"type": "input.text", "options": {"token": "city", "defaultValue": "Zürich"}}
    [check] = await dashboards.check_searches(FakeSplunk(), d)
    assert 'city="Zürich"' in check.query


def test_placeholders_are_removed_when_there_is_no_theme():
    d = dashboard(underLabel="#000000 is black", seriesColors=["#000000", "#000000"])
    options = dashboards.drop_placeholders(d)["visualizations"]["viz_total"]["options"]
    assert options == {"underLabel": "#000000 is black"}
    assert d["visualizations"]["viz_total"]["options"]["majorColor"] == "#000000"  # works on a copy
