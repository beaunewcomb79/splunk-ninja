"""Dashboard files: names, edits, the XML envelope, read-only searches."""

from __future__ import annotations

import json
import re

import pytest

from src.pipeline import dashboards
from src.pipeline.args import parse
from src.pipeline.dashboards import EditError, Target, apply_changes
from src.pipeline.spl import NotAllowed, check_read_only
from tests.pipeline_fakes import FakeSplunk, dashboard


def test_names_and_hashes_stay_what_they_were():
    # Builds saved before the pipeline moved to Python must keep their identity.
    assert Target.new("test2", "", "test").view_name == "test2--default--b1--28e0541d"
    assert Target.new("website-traffic", "ocean-glass", "demo-baseline").hash == "07f274fa"


def test_target_reads_its_own_path_back():
    t = Target.new("a-b", "ocean-glass", "demo")
    assert Target.from_file(t.json_path) == t
    assert Target.from_file("elsewhere/a--b--b1.json") is None


def test_next_build_counts_up_and_a_new_theme_starts_its_own_line(tmp_path):
    first = Target.new("a", "x", "demo")
    (tmp_path / "projects/demo/dashboards").mkdir(parents=True)
    (tmp_path / first.json_path).write_text("{}")
    assert first.next_build(tmp_path).build_seq == 2
    assert first.next_build(tmp_path, 7).build_seq == 7
    other = first.next_build(tmp_path, theme="y")
    assert other.build_seq == 1 and other.hash != first.hash


def test_arguments_cannot_leave_the_projects_folder():
    assert parse("x --project ../../etc").project == "default"
    assert parse("x --theme ../../etc/passwd").theme == "passwd"
    assert parse("x --name 'a b' --theme none").theme == ""


def test_the_prompt_keeps_its_own_words():
    args = parse('Show "a --b" by day --project p --quick')
    assert args.text == 'Show "a --b" by day' and args.switches == {"quick"}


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


async def test_text_that_only_mentions_a_command_is_fine():
    await check_read_only(FakeSplunk(), 'index=a "| delete" | stats count as collect')


def test_placeholders_are_removed_when_there_is_no_theme():
    clean = dashboards.drop_placeholders({"a": {"color": "#000000", "keep": 1, "series": ["#000000"]}, "inputs": {}})
    assert clean == {"a": {"keep": 1}, "inputs": {}}
