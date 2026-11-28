import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from export_graph_data import build_case_payload, build_manifest, discover_cases, export_all
from graph_csv import EDGE_COLUMNS, NODE_COLUMNS


def _write_csv(path: Path, columns: tuple, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def _write_case_graph(directory: Path, case_id: str, label: str = "case") -> None:
    _write_csv(
        directory / f"{case_id}-nodes.csv",
        NODE_COLUMNS,
        [{"case_id": case_id, "node_id": "P1", "type": "Patient", "label": label, "attributes": ""}],
    )
    _write_csv(directory / f"{case_id}-edges.csv", EDGE_COLUMNS, [])


class DiscoverCasesTests(unittest.TestCase):
    def test_finds_cases_across_available_sources_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_case_graph(root / "data" / "processed", "CASE1")
            _write_case_graph(root / "src" / "stopwords" / "output", "CASE1")
            _write_case_graph(root / "src" / "stopwords" / "output", "CASE2")
            # src/sintagmas/output nem existe -- não deve quebrar a varredura.

            cases = discover_cases(root)

            self.assertEqual(set(cases.keys()), {"CASE1", "CASE2"})
            self.assertEqual(set(cases["CASE1"].keys()), {"combinado", "stopwords"})
            self.assertEqual(set(cases["CASE2"].keys()), {"stopwords"})

    def test_ignores_nodes_csv_without_matching_edges_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / "src" / "tokenizacao" / "output"
            directory.mkdir(parents=True)
            _write_csv(
                directory / "CASE1-nodes.csv",
                NODE_COLUMNS,
                [{"case_id": "CASE1", "node_id": "P1", "type": "Patient", "label": "x", "attributes": ""}],
            )
            # sem CASE1-edges.csv

            cases = discover_cases(root)

            self.assertEqual(cases, {})

    def test_finds_projeto2_graphs_from_sibling_project2_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            project1_root = tmp_root / "project1"
            _write_case_graph(project1_root / "data" / "processed", "CASE1")
            _write_case_graph(tmp_root / "project2" / "data" / "grafo", "CASE1")

            cases = discover_cases(project1_root)

            self.assertEqual(set(cases["CASE1"].keys()), {"combinado", "projeto2"})

    def test_finds_projeto3_graphs_from_sibling_project3_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            project1_root = tmp_root / "project1"
            _write_case_graph(project1_root / "data" / "processed", "CASE1")
            _write_case_graph(tmp_root / "project3" / "data" / "processed" / "grafo" / "aluno", "CASE1")

            cases = discover_cases(project1_root)

            self.assertEqual(set(cases["CASE1"].keys()), {"combinado", "projeto3"})


class BuildCasePayloadTests(unittest.TestCase):
    def test_includes_case_text_when_known(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            _write_case_graph(directory, "CASE1")
            sources = {"combinado": directory}

            payload = build_case_payload("CASE1", sources, {"CASE1": "texto do caso"})

            self.assertEqual(payload["case_text"], "texto do caso")
            self.assertEqual(list(payload["graphs"].keys()), ["combinado"])

    def test_omits_case_text_when_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            _write_case_graph(directory, "CASE1")
            sources = {"combinado": directory}

            payload = build_case_payload("CASE1", sources, {})

            self.assertNotIn("case_text", payload)

    def test_adds_projeto1_alias_when_projeto2_and_combinado_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_case_graph(root / "combinado", "CASE1", label="grafo combinado P1")
            _write_case_graph(root / "projeto2", "CASE1", label="grafo P2")
            sources = {"combinado": root / "combinado", "projeto2": root / "projeto2"}

            payload = build_case_payload("CASE1", sources, {})

            self.assertEqual(set(payload["graphs"].keys()), {"projeto2", "projeto1"})
            self.assertNotIn("combinado", payload["graphs"])
            self.assertEqual(payload["graphs"]["projeto1"]["nodes"][0]["label"], "grafo combinado P1")
            self.assertNotEqual(payload["graphs"]["projeto1"], payload["graphs"]["projeto2"])

    def test_omits_projeto1_alias_when_only_one_of_the_pair_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_case_graph(root, "CASE1")

            only_combinado = build_case_payload("CASE1", {"combinado": root}, {})
            only_projeto2 = build_case_payload("CASE1", {"projeto2": root}, {})

            self.assertNotIn("projeto1", only_combinado["graphs"])
            self.assertNotIn("projeto1", only_projeto2["graphs"])

    def test_includes_projeto3_without_disturbing_projeto1_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_case_graph(root / "combinado", "CASE1", label="grafo combinado P1")
            _write_case_graph(root / "projeto2", "CASE1", label="grafo P2")
            _write_case_graph(root / "projeto3", "CASE1", label="grafo aluno P3")
            sources = {
                "combinado": root / "combinado",
                "projeto2": root / "projeto2",
                "projeto3": root / "projeto3",
            }

            payload = build_case_payload("CASE1", sources, {})

            self.assertEqual(set(payload["graphs"].keys()), {"projeto1", "projeto2", "projeto3"})
            self.assertEqual(payload["graphs"]["projeto3"]["nodes"][0]["label"], "grafo aluno P3")

    def test_includes_projeto3_alone_when_outside_the_p1_p2_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_case_graph(root, "CASE1")

            payload = build_case_payload("CASE1", {"projeto3": root}, {})

            self.assertEqual(set(payload["graphs"].keys()), {"projeto3"})


class BuildManifestTests(unittest.TestCase):
    def test_lists_cases_sorted_with_their_graph_keys(self):
        payloads = {
            "CASE2": {"graphs": {"stopwords": {}}},
            "CASE1": {"graphs": {"combinado": {}, "stopwords": {}}},
        }

        manifest = build_manifest(payloads)

        self.assertEqual(
            manifest,
            {
                "cases": [
                    {"case_id": "CASE1", "graphs": ["combinado", "stopwords"]},
                    {"case_id": "CASE2", "graphs": ["stopwords"]},
                ]
            },
        )


class ExportAllTests(unittest.TestCase):
    def test_writes_case_files_and_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_case_graph(root / "data" / "processed", "CASE1")
            _write_case_graph(root / "src" / "stopwords" / "output", "CASE1")
            _write_case_graph(root / "src" / "stopwords" / "output", "CASE2")
            _write_csv(
                root / "data" / "case_texts.csv",
                ("case_id", "case_text"),
                [{"case_id": "CASE1", "case_text": "texto do CASE1"}],
            )
            output_dir = root / "visualizer" / "data"

            manifest = export_all(root, output_dir)

            self.assertEqual(
                manifest,
                {
                    "cases": [
                        {"case_id": "CASE1", "graphs": ["combinado", "stopwords"]},
                        {"case_id": "CASE2", "graphs": ["stopwords"]},
                    ]
                },
            )
            self.assertEqual(json.loads((output_dir / "manifest.json").read_text()), manifest)

            case1 = json.loads((output_dir / "CASE1.json").read_text())
            self.assertEqual(case1["case_text"], "texto do CASE1")
            self.assertEqual(set(case1["graphs"].keys()), {"combinado", "stopwords"})

            case2 = json.loads((output_dir / "CASE2.json").read_text())
            self.assertNotIn("case_text", case2)

    def test_includes_projeto1_alias_when_projeto2_graph_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            project1_root = tmp_root / "project1"
            _write_case_graph(project1_root / "data" / "processed", "CASE1", label="grafo combinado P1")
            _write_case_graph(tmp_root / "project2" / "data" / "grafo", "CASE1", label="grafo P2")
            output_dir = project1_root / "visualizer" / "data"

            manifest = export_all(project1_root, output_dir)

            self.assertEqual(
                manifest,
                {"cases": [{"case_id": "CASE1", "graphs": ["projeto1", "projeto2"]}]},
            )
            case1 = json.loads((output_dir / "CASE1.json").read_text())
            self.assertNotIn("combinado", case1["graphs"])
            self.assertEqual(case1["graphs"]["projeto1"]["nodes"][0]["label"], "grafo combinado P1")
            self.assertNotEqual(case1["graphs"]["projeto1"], case1["graphs"]["projeto2"])

    def test_includes_projeto3_graph_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            project1_root = tmp_root / "project1"
            _write_case_graph(project1_root / "data" / "processed", "CASE1", label="grafo combinado P1")
            _write_case_graph(tmp_root / "project2" / "data" / "grafo", "CASE1", label="grafo P2")
            _write_case_graph(
                tmp_root / "project3" / "data" / "processed" / "grafo" / "aluno",
                "CASE1",
                label="grafo aluno P3",
            )
            output_dir = project1_root / "visualizer" / "data"

            manifest = export_all(project1_root, output_dir)

            self.assertEqual(
                manifest,
                {"cases": [{"case_id": "CASE1", "graphs": ["projeto1", "projeto2", "projeto3"]}]},
            )
            case1 = json.loads((output_dir / "CASE1.json").read_text())
            self.assertEqual(case1["graphs"]["projeto3"]["nodes"][0]["label"], "grafo aluno P3")


if __name__ == "__main__":
    unittest.main()
