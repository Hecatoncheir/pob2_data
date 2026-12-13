package data

import (
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
)

type Library struct {
	Root   string
	Output string
}

type CatalogInfo struct {
	Name     string         `json:"name"`
	Version  version        `json:"version"`
	Sections map[string]int `json:"sections"`
}

type Catalogs struct {
	Indexes []CatalogInfo `json:"indexes"`
}

func ValidName(name string) bool {
	return name != "." && filepath.IsLocal(name) && !strings.ContainsAny(name, "/\\:\x00") && !strings.HasPrefix(name, ".")
}

func folder(path string) (string, error) {
	info, err := os.Lstat(path)
	if err != nil {
		return "", err
	}
	if !info.IsDir() {
		return "", fmt.Errorf("ожидается обычная папка")
	}
	return path, nil
}

// Имя индекса приходит от MCP. Корни доступа задаются только при запуске.
func (l Library) IndexPath(name string) (string, error) {
	if name == "catalog" {
		return folder(filepath.Join(l.Root, "catalog"))
	}
	group, sub, _ := strings.Cut(name, "/")
	if !ValidName(sub) {
		return "", fmt.Errorf("укажите имя индекса из списка")
	}
	switch group {
	case "history":
		dir, err := folder(filepath.Join(l.Root, "history"))
		if err != nil {
			return "", err
		}
		return folder(filepath.Join(dir, sub))
	case "out":
		if l.Output != "" {
			return folder(filepath.Join(l.Output, sub))
		}
	}
	return "", fmt.Errorf("неизвестный индекс %q", name)
}

func (l Library) List() (Catalogs, error) {
	var result Catalogs
	if err := result.add("catalog", filepath.Join(l.Root, "catalog")); err != nil {
		return result, err
	}
	if err := result.discover("history", filepath.Join(l.Root, "history")); err != nil {
		return result, err
	}
	if l.Output != "" {
		err := result.discover("out", l.Output)
		return result, err
	}
	return result, nil
}

func (c *Catalogs) add(name, path string) error {
	dir, err := folder(path)
	if err != nil {
		return err
	}
	meta, err := readIndex(dir)
	if err != nil {
		return err
	}
	c.Indexes = append(c.Indexes, CatalogInfo{name, meta.Version, meta.Sections})
	return nil
}

func (c *Catalogs) discover(prefix, dir string) error {
	if _, err := folder(dir); err != nil {
		if errors.Is(err, os.ErrNotExist) {
			return nil
		}
		return err
	}
	items, err := os.ReadDir(dir)
	if err != nil {
		return err
	}
	for _, d := range items {
		if !d.IsDir() || !ValidName(d.Name()) {
			continue
		}
		path := filepath.Join(dir, d.Name())
		if _, err = os.Lstat(filepath.Join(path, "index.json")); errors.Is(err, os.ErrNotExist) {
			continue
		}
		if err = c.add(prefix+"/"+d.Name(), path); err != nil {
			return err
		}
	}
	return nil
}
