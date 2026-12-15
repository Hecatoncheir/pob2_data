package main

import (
	"context"
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"slices"
	"testing"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"
)

// Запускаем настоящую точку входа в дочернем процессе, включая разбор флагов и stdio.
func TestMain(m *testing.M) {
	if len(os.Args) > 1 && os.Args[1] == "run-pob2-data" {
		os.Args = os.Args[1:]
		main()
		return
	}
	os.Exit(m.Run())
}

func process(t *testing.T, args ...string) *exec.Cmd {
	t.Helper()
	bin, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	cmd := exec.CommandContext(t.Context(), bin, append([]string{"run-pob2-data"}, args...)...)
	cmd.Stderr = os.Stderr
	cmd.Dir = t.TempDir()
	return cmd
}

func connect(t *testing.T, root string, args ...string) *mcp.ClientSession {
	t.Helper()
	cmd := process(t, append([]string{"mcp", "--root", root}, args...)...)
	client := mcp.NewClient(&mcp.Implementation{Name: "test", Version: "1"}, nil)
	ctx, cancel := context.WithTimeout(t.Context(), time.Minute)
	t.Cleanup(cancel)
	session, err := client.Connect(ctx, &mcp.CommandTransport{Command: cmd, TerminateDuration: 3 * time.Second}, nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { session.Close() })
	return session
}

type params map[string]any

func call(t *testing.T, s *mcp.ClientSession, name string, args params, wantError bool) any {
	t.Helper()
	r, err := s.CallTool(t.Context(), &mcp.CallToolParams{Name: "pob2_data_" + name, Arguments: args})
	if err != nil {
		t.Fatal(err)
	}
	if r.IsError != wantError {
		t.Fatalf("%s, ошибка=%v, ответ %v", name, r.IsError, r.Content)
	}
	return r.StructuredContent
}

func equivalent(t *testing.T, s *mcp.ClientSession, name string, args params, cli ...string) {
	t.Helper()
	got := call(t, s, name, args, false)
	raw, err := process(t, append([]string{name}, cli...)...).Output()
	if err != nil {
		t.Fatal(err)
	}
	var expected any
	if err = json.Unmarshal(raw, &expected); err != nil {
		t.Fatal(err)
	}
	if !reflect.DeepEqual(got, expected) {
		t.Fatalf("ответы CLI и MCP для %s различаются", name)
	}
}

func TestReadOnlyServer(t *testing.T) {
	root, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	s := connect(t, root)
	list, err := s.ListTools(t.Context(), nil)
	if err != nil {
		t.Fatal(err)
	}
	var names []string
	for _, tool := range list.Tools {
		names = append(names, tool.Name)
		if tool.Annotations == nil || !tool.Annotations.ReadOnlyHint {
			t.Fatal(tool.Name)
		}
	}
	slices.Sort(names)
	if !slices.Equal(names, []string{"pob2_data_compare", "pob2_data_compare_build", "pob2_data_effects", "pob2_data_list", "pob2_data_manifest", "pob2_data_review", "pob2_data_search", "pob2_data_verify"}) {
		t.Fatal(names)
	}
	equivalent(t, s, "list", params{}, "--root", root)
	equivalent(t, s, "manifest", params{}, "--data", filepath.Join(root, "data"))
	if !reflect.DeepEqual(call(t, s, "verify", params{}, false), call(t, s, "manifest", params{}, false)) {
		t.Fatal("комплект не совпадает с манифестом")
	}
	catalog := filepath.Join(root, "catalog")
	old := filepath.Join(root, "history", "0.5.5")
	before := params{"to": params{"tree": "1"}, "status": "partial", "after": params{"Life": 10}}
	after := params{"to": params{"tree": "2"}, "status": "partial", "after": params{"Life": 15}}
	call(t, s, "compare_build", params{"before": before, "after": after}, false)
	call(t, s, "compare_build", params{"before": params{}, "after": after}, true)
	equivalent(t, s, "review", params{"from": "history/0.5.5", "to": "catalog", "limit": 3}, "--from", old, "--to", catalog, "--limit", "3")
	call(t, s, "review", params{"from": "../catalog", "to": "catalog"}, true)
	equivalent(t, s, "compare", params{"from": "history/0.5.5", "to": "catalog"}, "--from", old, "--to", catalog)
	equivalent(t, s, "compare", params{"from": "history/0.5.5", "to": "catalog", "details": true, "section": "nodes", "kind": "changed", "offset": 10}, "--from", old, "--to", catalog, "--details", "--section", "nodes", "--kind", "changed", "--offset", "10", "--limit", "10")
	equivalent(t, s, "search", params{"section": "monsters", "query": "Ксешт"}, "--index", catalog, "--section", "monsters", "--query", "Ксешт")
	equivalent(t, s, "search", params{"section": "gems", "query": "Морозный шар"}, "--index", catalog, "--section", "gems", "--query", "Морозный шар")
	call(t, s, "search", params{"index": "../catalog"}, true)
	call(t, s, "search", params{"index": "out/hidden"}, true)
	call(t, s, "compare", params{"from": "history/0.5.5", "to": "catalog", "section": "gems"}, true)
}

func TestOutputServer(t *testing.T) {
	root, err := filepath.Abs("../..")
	if err != nil {
		t.Fatal(err)
	}
	out := t.TempDir()
	s := connect(t, root, "--out-dir", out)
	for _, name := range []string{"../new", "..\\new", "/tmp/new", ".", "C:Test", "hidden/name", ".."} {
		call(t, s, "index", params{"name": name}, true)
	}
	index := params{"name": "old", "previous": true}
	call(t, s, "index", index, false)
	call(t, s, "index", index, true)
	equivalent(t, s, "list", params{}, "--root", root, "--out-dir", out)
	equivalent(t, s, "compare", params{"from": "out/old", "to": "catalog"}, "--from", filepath.Join(out, "old"), "--to", filepath.Join(root, "catalog"))
	call(t, s, "pack", params{"name": "new.txt"}, true)
	call(t, s, "pack", params{"name": "test.zip"}, false)
	call(t, s, "pack", params{"name": "test.zip"}, true)
}
