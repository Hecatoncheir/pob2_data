package data

import (
	"archive/zip"
	"bytes"
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"reflect"
	"testing"
)

const source = "../../data"
const lock = "../../release.json"

func TestOfficialComparison(t *testing.T) {
	r, err := Compare("../../history/1.0.0", "../../catalog", Options{})
	if err != nil {
		t.Fatal(err)
	}
	if r.Total != 76 || r.Sections["nodes"] != (counts{17, 1, 58}) || len(r.Sections) != 4 || len(r.Skipped) != 5 || len(r.Entries) > 0 {
		t.Fatal(r)
	}
	if _, err = Compare("../../history/1.0.0", "../../catalog", Options{Section: "gems"}); err == nil {
		t.Fatal("У архива нет камней")
	}
}

func TestReadyIndexes(t *testing.T) {
	for _, archive := range []bool{false, true} {
		want := "../../catalog"
		if archive {
			want = "../../history/1.0.0"
		}
		dir := filepath.Join(t.TempDir(), "index")
		if err := Index(source, dir, archive); err != nil {
			t.Fatal(err)
		}
		if err := Index(source, dir, archive); err == nil {
			t.Fatal("Повторная запись индекса")
		}
		same, err := Compare(dir, want, Options{})
		if err != nil || same.Total != 0 || same.From != same.To {
			t.Fatal(same, err)
		}
		if err = os.WriteFile(filepath.Join(dir, "nodes.jsonl"), []byte("{}\n"), 0600); err != nil {
			t.Fatal(err)
		}
		if _, err = Compare(dir, want, Options{}); err == nil {
			t.Fatal("Принят повреждённый индекс")
		}
	}
}

func TestDetails(t *testing.T) {
	r := Report{Sections: map[string]counts{}}
	old := rows{"a": json.RawMessage(`"Лед"`), "c": json.RawMessage(`"Лёд"`), "unchanged": json.RawMessage("1")}
	now := rows{"b": json.RawMessage(`"ЛЕД"`), "c": json.RawMessage(`"лед"`), "unchanged": json.RawMessage("1")}
	r.compare("gems", old, now, Options{Details: true, Query: "лед"})
	if r.Total != 3 || r.Sections["gems"] != (counts{1, 1, 1}) || len(r.Entries) != 3 {
		t.Fatal(r)
	}
	last := r.Entries[2]
	if last.ID != "c" || !bytes.Equal(last.Before, old["c"]) || !bytes.Equal(last.After, now["c"]) {
		t.Fatal(last)
	}
}

func TestRejectInvalidGraph(t *testing.T) {
	g := &Graph{Nodes: map[int]node{1: {Passive: Passive{ID: "A"}, Edges: []int{2}}}}
	if _, err := g.catalog(); err == nil {
		t.Fatal("Ссылка на отсутствующую позицию")
	}
	g.Nodes[2] = node{Passive: Passive{ID: "A"}}
	if _, err := g.catalog(); err == nil {
		t.Fatal("Повторный ID")
	}
}

func TestRelease(t *testing.T) {
	m, err := Verify(source, lock)
	if err != nil {
		t.Fatal(err)
	}
	if m.Version.Client != "27615557" || m.Counts["items"] != 1969 || m.Counts["gems"] != 1494 {
		t.Fatal(m)
	}
	temp := t.TempDir()
	dest := filepath.Join(temp, "result.zip")
	if err = Pack(source, lock, dest); err != nil {
		t.Fatal(err)
	}
	if err = Pack(source, lock, dest); !os.IsExist(err) {
		t.Fatal("Ожидался отказ перезаписи", err)
	}
	archive, err := zip.OpenReader(dest)
	if err != nil {
		t.Fatal(err)
	}
	defer archive.Close()
	actual := map[string]string{}
	for _, f := range archive.File {
		r, err := f.Open()
		if err != nil {
			t.Fatal(err)
		}
		h := sha256.New()
		_, err = io.Copy(h, r)
		r.Close()
		if err != nil {
			t.Fatal(err)
		}
		actual[f.Name] = fmt.Sprintf("%x", h.Sum(nil))
	}
	want := map[string]string{"release.json": fmt.Sprintf("%x", sha256.Sum256(m.JSON()))}
	for path, hash := range m.SHA256 {
		want[destination(path)] = hash
	}
	if !reflect.DeepEqual(actual, want) || len(archive.File) != len(paths)+1 {
		t.Fatal(actual)
	}
	m.SHA256["ui/client-data.json"] = "bad"
	invalid := filepath.Join(temp, "bad.json")
	if err = os.WriteFile(invalid, m.JSON(), 0600); err != nil {
		t.Fatal(err)
	}
	if _, err = Verify(source, invalid); err == nil {
		t.Fatal("Неверная сумма принята")
	}
}

func TestCatalogBeforeMonsters(t *testing.T) {
	dir := filepath.Join(t.TempDir(), "index")
	if err := Index(source, dir, false); err != nil {
		t.Fatal(err)
	}
	v, err := readIndex(dir)
	if err != nil {
		t.Fatal(err)
	}
	delete(v.Sections, "monsters")
	delete(v.SHA256, "monsters")
	b, err := json.Marshal(v)
	if err != nil {
		t.Fatal(err)
	}
	if err = os.WriteFile(filepath.Join(dir, "index.json"), b, 0600); err != nil {
		t.Fatal(err)
	}
	if err = os.Remove(filepath.Join(dir, "monsters.jsonl")); err != nil {
		t.Fatal(err)
	}
	r, err := Compare(dir, "../../catalog", Options{})
	if err != nil || r.Total != 0 || !reflect.DeepEqual(r.Skipped, []string{"monsters"}) {
		t.Fatal(r, err)
	}
}

func TestMonsterCatalog(t *testing.T) {
	c, _, err := Load("../../data", false)
	if err != nil {
		t.Fatal(err)
	}
	key := "Metadata/Monsters/Breach/BreachOverseerBoss/ItThatReturned"
	entry, ok := c["monsters"][key].(map[string]any)
	if !ok || entry["kind"] != "pinnacle" || entry["ru"] == "" || len(c["monsters"]) != 379 {
		t.Fatal(entry)
	}
}
