"""Untrusted case content must not escape the case or rewrite original evidence."""

import json
import sqlite3

import numpy as np
import pytest

from conftest import make_manifest
from sonicclue.domain.errors import ImportSafetyError, IntegrityError, StorageError
from sonicclue.domain.model import AnalysisConfig, AnalysisResult, CaptureManifest, utcnow
from sonicclue.storage.archive import export_case, import_case
from sonicclue.storage import store as store_module
from sonicclue.storage.files import make_readonly
from sonicclue.storage.store import CaseStore, Workspace


def _analysis(arrays_file):
    return AnalysisResult(id="an-test01", capture_id="cap-test01", created_utc=utcnow(),
                          config=AnalysisConfig(), algorithm_version="test", tier=1,
                          channels=[], arrays_file=arrays_file, software_version="test")


@pytest.mark.parametrize("absolute", [False, True])
def test_array_reference_cannot_read_outside_derived(tmp_path, absolute):
    with Workspace(tmp_path / "source").create_case("source") as store:
        external = store.path / "reports" / "private.npz"
        np.savez(external, secret=np.array([17]))
        filename = str(external) if absolute else "../reports/private.npz"
        result = _analysis(filename)
        with pytest.raises(IntegrityError, match="unsafe"):
            store.load_arrays(result)
        store.put("analysis", result, parent=result.capture_id)
        assert any("unsafe" in problem for problem in store.verify())


def test_archive_rejects_external_array_reference_without_installing_case(tmp_path):
    external = tmp_path / "private.npz"
    np.savez(external, secret=np.array([17]))
    with Workspace(tmp_path / "source").create_case("source") as store:
        result = _analysis(str(external))
        store.put("analysis", result, parent=result.capture_id)
        path = tmp_path / "external.scarchive"
        export_case(store, path)
    target = Workspace(tmp_path / "target")
    with pytest.raises(ImportSafetyError, match="unsafe"):
        import_case(path, target)
    assert list((target.root / "cases").iterdir()) == []
    with np.load(external) as saved:
        np.testing.assert_array_equal(saved["secret"], [17])


def test_duplicate_capture_save_leaves_original_manifest_unchanged(tmp_path):
    with Workspace(tmp_path / "source").create_case("source") as store:
        original = make_manifest(0).model_copy(update={"case_id": store.case.id})
        store.save_capture(original)
        path = store.capture_dir(original.id) / "manifest.json"
        before = path.read_bytes()
        replacement = original.model_copy(update={"software_version": "changed"})
        with pytest.raises(StorageError) as error:
            store.save_capture(replacement)
        assert error.value.code == "SC_IMMUTABLE"
        assert path.read_bytes() == before
        assert store.get("capture", original.id) == original


def test_capture_put_is_immutable_by_default(tmp_path):
    with Workspace(tmp_path / "source").create_case("source") as store:
        original = make_manifest(0).model_copy(update={"case_id": store.case.id})
        store.save_capture(original)
        with pytest.raises(StorageError) as error:
            store.put("capture", original.model_copy(update={"software_version": "changed"}))
        assert error.value.code == "SC_IMMUTABLE"
        assert store.get("capture", original.id) == original


def test_readonly_capture_save_does_not_create_files(tmp_path):
    workspace = Workspace(tmp_path / "source")
    with workspace.create_case("source") as store:
        case_id = store.case.id
    with workspace.open_case(case_id, readonly=True) as store:
        manifest = make_manifest(0).model_copy(update={"case_id": case_id})
        with pytest.raises(StorageError) as error:
            store.save_capture(manifest)
        assert error.value.code == "SC_READONLY"
        assert not store.capture_dir(manifest.id).exists()


@pytest.mark.parametrize("operation", ["writer", "analysis", "recovery"])
def test_readonly_store_refuses_file_writes_before_touching_disk(tmp_path, operation):
    workspace = Workspace(tmp_path / "source")
    with workspace.create_case("source") as store:
        case_id = store.case.id
        unfinished = store.capture_dir("cap-orphan")
        unfinished.mkdir()
        (unfinished / "chunk_00000.wav.part").write_bytes(b"unfinished")
    with workspace.open_case(case_id, readonly=True) as store:
        before = set(store.path.rglob("*"))
        with pytest.raises(StorageError) as error:
            if operation == "writer":
                store.new_capture_writer("cap-test01", 8000, 1, {})
            elif operation == "analysis":
                store.save_analysis(_analysis(None), {"values": np.array([17])})
            else:
                store.recover()
        assert error.value.code == "SC_READONLY"
        assert set(store.path.rglob("*")) == before


def test_readonly_open_never_creates_case_subdirectories(tmp_path):
    workspace = Workspace(tmp_path / "source")
    with workspace.create_case("source") as store:
        case_id = store.case.id
        case_path = store.path
    for name in ("captures", "derived", "reports"):
        (case_path / name).rmdir()
    with workspace.open_case(case_id, readonly=True) as store:
        assert store.case.id == case_id
        assert store.verify() == []
    assert not any((case_path / name).exists() for name in ("captures", "derived", "reports"))


def test_archive_verifies_readonly_before_installing_case(tmp_path, monkeypatch):
    with Workspace(tmp_path / "source").create_case("source") as store:
        path = tmp_path / "source.scarchive"
        export_case(store, path)
    verified = []
    original_verify = CaseStore.verify

    def verify(store):
        verified.append(store.readonly)
        return original_verify(store)

    monkeypatch.setattr(CaseStore, "verify", verify)
    target = Workspace(tmp_path / "target")
    imported_id = import_case(path, target)
    assert verified == [True]
    with target.open_case(imported_id) as store:
        assert store.verify() == []


def _archive_with_orphan_journal(tmp_path, chunk_file=None, changed_header=None):
    with Workspace(tmp_path / "source").create_case("source") as store:
        header = make_manifest(0, cid="cap-orphan").model_copy(update={"case_id": store.case.id}).model_dump(mode="json")
        header.update(changed_header or {})
        chunks = [] if chunk_file is None else [
            {"file": chunk_file, "start_frame": 0, "frames": 1, "sha256": "0" * 64}]
        directory = store.capture_dir("cap-orphan")
        directory.mkdir()
        (directory / "journal.json").write_text(json.dumps({
            "capture_id": "cap-orphan", "header": header, "chunks": chunks}))
        path = tmp_path / "orphan.scarchive"
        export_case(store, path)
    return path


@pytest.mark.parametrize("reference", ["absolute", "traversal", ".", ".."])
def test_archive_journal_paths_are_validated_before_hashing(tmp_path, monkeypatch, reference):
    target = Workspace(tmp_path / "target")
    victim = target.root / "cases" / "victim.bin"
    victim.write_bytes(b"outside the imported case")
    filename = str(victim) if reference == "absolute" else (
        "../../../victim.bin" if reference == "traversal" else reference)
    path = _archive_with_orphan_journal(tmp_path, chunk_file=filename)
    reads = []

    def hash_file(candidate):
        reads.append(candidate)
        return "0" * 64

    monkeypatch.setattr(store_module, "sha256_file", hash_file)
    imported_id = import_case(path, target)
    assert reads == []
    with target.open_case(imported_id) as store:
        assert store.list("capture") == []
        assert any(row["action"] == "capture.recover_failed" for row in store.audit_log())
    assert victim.read_bytes() == b"outside the imported case"


@pytest.mark.parametrize("field,value", [("id", "cap-foreign"), ("case_id", "case-foreign")])
def test_archive_journal_cannot_reassign_a_capture_to_another_owner(tmp_path, field, value):
    path = _archive_with_orphan_journal(tmp_path, changed_header={field: value})
    target = Workspace(tmp_path / "target")
    imported_id = import_case(path, target)
    with target.open_case(imported_id) as store:
        assert store.list("capture") == []
        assert any(row["action"] == "capture.recover_failed" for row in store.audit_log())
        assert not store.capture_dir("cap-foreign").exists()


def test_archive_roundtrip_restores_original_evidence_write_protection(tmp_path):
    with Workspace(tmp_path / "source").create_case("source") as store:
        header = make_manifest(32, cid="cap-original", fs=8000, source="import").model_copy(
            update={"case_id": store.case.id}).model_dump(mode="json")
        writer = store.new_capture_writer(header["id"], 8000, 1, header)
        samples = np.arange(32, dtype=np.float32).reshape(-1, 1) / 100
        writer.write(samples)
        manifest = CaptureManifest.model_validate({**header, "chunks": writer.close()})
        store.save_capture(manifest)
        original = store.capture_dir(manifest.id) / "original.wav"
        original.write_bytes(b"original import bytes")
        make_readonly(original)
        path = tmp_path / "protected.scarchive"
        export_case(store, path)
    target = Workspace(tmp_path / "target")
    imported_id = import_case(path, target)
    with target.open_case(imported_id) as store:
        directory = store.capture_dir(manifest.id)
        for filename in [chunk.file for chunk in manifest.chunks] + ["original.wav"]:
            assert (directory / filename).stat().st_mode & 0o222 == 0
        np.testing.assert_array_equal(store.load_capture_data(store.get("capture", manifest.id)), samples)
        assert (directory / "original.wav").read_bytes() == b"original import bytes"
        assert store.verify() == []


def _reject_capture_audit(store):
    with store._tx() as connection:
        connection.execute("""CREATE TRIGGER reject_capture_add BEFORE INSERT ON audit
            WHEN NEW.action = 'capture.add'
            BEGIN SELECT RAISE(ABORT, 'injected capture audit failure'); END""")


def _allow_capture_audit(store):
    with store._tx() as connection:
        connection.execute("DROP TRIGGER reject_capture_add")


def test_capture_audit_failure_rolls_back_and_can_retry(tmp_path):
    with Workspace(tmp_path / "source").create_case("source") as store:
        manifest = make_manifest(0).model_copy(update={"case_id": store.case.id})
        _reject_capture_audit(store)
        with pytest.raises(sqlite3.IntegrityError, match="injected capture audit failure"):
            store.save_capture(manifest)
        assert store.get("capture", manifest.id) is None
        assert not any(row["action"] == "capture.add" for row in store.audit_log())
        _allow_capture_audit(store)
        store.save_capture(manifest)
        assert store.get("capture", manifest.id) == manifest
        assert sum(row["action"] == "capture.add" for row in store.audit_log()) == 1


@pytest.mark.parametrize("kind", ["audio", "bridge"])
def test_import_audit_failure_keeps_case_consistent(app, tmp_path, kind):
    app.create_case("import audit failure")
    if kind == "audio":
        import soundfile as sf

        source = tmp_path / "original.wav"
        sf.write(source, np.linspace(-0.1, 0.1, 800, dtype=np.float32), 8000, subtype="FLOAT")
        import_recording = app.import_audio
    else:
        from sonicclue.domain.model import BridgeData, BridgeHello
        from sonicclue.sensors.bridge import encode_data, encode_hello

        source = tmp_path / "original.bin"
        hello = BridgeHello(protocol_version=1, device_model="test", firmware_version="test",
                            sample_rate_hz=1000, axes=1, full_scale_g=4)
        data = BridgeData(seq=0, sample_counter=0, device_time_us=0, axes=1, samples=[[i] for i in range(50)])
        source.write_bytes(encode_hello(hello) + encode_data(data))
        import_recording = app.import_bridge
    original = source.read_bytes()
    _reject_capture_audit(app.store)
    with pytest.raises(sqlite3.IntegrityError, match="injected capture audit failure"):
        import_recording(source)
    assert app.captures() == []
    assert app.verify_case() == []
    assert list((app.store.path / "captures").iterdir()) == []
    assert source.read_bytes() == original
    _allow_capture_audit(app.store)
    manifest = import_recording(source)
    assert app.capture(manifest.id) == manifest
    assert app.verify_case() == []
    assert sum(row["action"] == "capture.add" for row in app.store.audit_log()) == 1


@pytest.mark.parametrize("journal", [False, True])
def test_archive_malformed_partial_directory_does_not_block_recovery(tmp_path, journal):
    with Workspace(tmp_path / "source").create_case("source") as store:
        orphan = store.capture_dir("cap-orphan")
        partial = orphan / "chunk_00000.wav.part"
        partial.mkdir(parents=True)
        (partial / "payload").write_bytes(b"unexpected directory contents")
        if journal:
            (orphan / "journal.json").write_text("{}")
        path = tmp_path / "malformed.scarchive"
        export_case(store, path)
    target = Workspace(tmp_path / "target")
    case_id = import_case(path, target)
    for _ in range(2):
        with target.open_case(case_id) as store:
            assert store.verify() == []
            assert store.list("capture") == []
            assert any(row["action"] == "capture.recover_failed" for row in store.audit_log())
            assert (store.capture_dir("cap-orphan") / "chunk_00000.wav.part" / "payload").read_bytes() == b"unexpected directory contents"
