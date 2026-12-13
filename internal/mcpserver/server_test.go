package mcpserver

import (
	"os"
	"os/exec"
	"path/filepath"
	"testing"

	"github.com/Hecatoncheir/pob2_data/internal/data"
)

func TestBlockedOutputs(t *testing.T) {
	base := t.TempDir()
	dir := filepath.Join(base, "Bundles2")
	if err := os.Mkdir(dir, 0700); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(dir, "_.index.bin"), nil, 0600); err != nil {
		t.Fatal(err)
	}
	for _, out := range []string{base, dir, filepath.Join(dir, "part")} {
		w := workspace{Library: data.Library{Output: out}}
		if !w.insideClient() {
			t.Fatal(out)
		}
	}
}

func TestUnknownSource(t *testing.T) {
	if _, err := exec.LookPath("python3"); err != nil {
		t.Skip("нет Python")
	}
	root := t.TempDir()
	w := workspace{Library: data.Library{Root: root, Output: t.TempDir()}, bundles: t.TempDir()}
	if err := os.Mkdir(filepath.Join(root, "tool"), 0700); err != nil {
		t.Fatal(err)
	}
	// Проверяем преобразование кода 4 и отделение диагностики от JSON.
	fixture := `import sys
print("проверка", file=sys.stderr)
print('{"changed":{"skillgems.datc64":{}}}')
sys.exit(4)
`
	if err := os.WriteFile(filepath.Join(root, "tool", "prepare.py"), []byte(fixture), 0600); err != nil {
		t.Fatal(err)
	}
	r, err := w.extract(t.Context(), "scan")
	if err != nil || r["changed"] == nil {
		t.Fatal(r, err)
	}
	if _, err = w.prepare(t.Context(), outputInput{Name: "next"}); err == nil {
		t.Fatal("неверный результат подготовки")
	}
	files, err := os.ReadDir(w.Output)
	if err != nil || len(files) != 0 {
		t.Fatal(files, err)
	}
}
