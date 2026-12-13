package mcpserver

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"

	"github.com/Hecatoncheir/pob2_data/internal/data"
	"github.com/Hecatoncheir/pob2_data/internal/pipeline"
)

type outputInput struct {
	Name string `json:"name" jsonschema:"Новое имя без пути в папке результатов"`
}

type indexInput struct {
	sourceInput
	outputInput
	Previous bool `json:"previous,omitempty" jsonschema:"Только архивное дерево"`
}

type packInput struct {
	sourceInput
	outputInput
}

func (w workspace) target(name string) (string, error) {
	if w.Output == "" || !data.ValidName(name) {
		return "", fmt.Errorf("укажите новое имя без пути")
	}
	path := filepath.Join(w.Output, name)
	if _, err := os.Lstat(path); !os.IsNotExist(err) {
		if err != nil {
			return "", err
		}
		return "", fmt.Errorf("результат %q уже существует", name)
	}
	return path, nil
}

func (w workspace) index(_ context.Context, in indexInput) (any, error) {
	dir, err := w.source(in.Source)
	if err != nil {
		return nil, err
	}
	out, err := w.target(in.Name)
	if err != nil {
		return nil, err
	}
	if err = data.Index(dir, out, in.Previous); err != nil {
		return nil, err
	}
	return map[string]string{"index": "out/" + in.Name}, nil
}

func (w workspace) pack(_ context.Context, in packInput) (any, error) {
	if !strings.HasSuffix(in.Name, ".zip") {
		return nil, fmt.Errorf("укажите имя с расширением .zip")
	}
	dir, err := w.source(in.Source)
	if err != nil {
		return nil, err
	}
	out, err := w.target(in.Name)
	if err != nil {
		return nil, err
	}
	if err = data.Pack(dir, filepath.Join(w.Root, "release.json"), out); err != nil {
		return nil, err
	}
	return map[string]string{"file": "out/" + in.Name}, nil
}

func (w workspace) scan(ctx context.Context, _ struct{}) (any, error) {
	return w.extract(ctx, "scan")
}

func (w workspace) prepare(ctx context.Context, in outputInput) (any, error) {
	out, err := w.target(in.Name)
	if err != nil {
		return nil, err
	}
	result, err := w.extract(ctx, "prepare", "--out", out)
	if err != nil {
		return nil, err
	}
	result["source"] = "out/" + in.Name
	return result, nil
}

// Вывод дочерних процессов не должен попадать в канал протокола MCP.
func (w workspace) extract(ctx context.Context, action string, extra ...string) (map[string]any, error) {
	args := append([]string{action, "--bundles", w.bundles}, extra...)
	cmd := pipeline.Command(ctx, w.Root, args...)
	raw, err := cmd.Output()
	if err != nil {
		var exit *exec.ExitError
		if !errors.As(err, &exit) {
			return nil, err
		}
		if exit.ExitCode() != 4 {
			return nil, fmt.Errorf("ошибка подготовки %s", strings.TrimSpace(string(exit.Stderr)))
		}
		if action == "prepare" {
			return nil, fmt.Errorf("источники изменились, комплект не создан. Проверьте pob2_data_scan")
		}
	}
	var result map[string]any
	if err = json.Unmarshal(raw, &result); err != nil {
		return nil, fmt.Errorf("не удалось прочитать отчёт проверки: %w", err)
	}
	return result, nil
}
