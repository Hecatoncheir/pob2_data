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
	"strings"
)

// В комплект разрешено копировать только перечисленные файлы.
var paths = []string{
	"engine/clientmeta/client.json",
	"engine/clientmeta/actions.json",
	"engine/clientmeta/affinities.json",
	"engine/clientmeta/encounters.json",
	"engine/native/previous.json.gz",
	"engine/native/tree.json.gz",
	"engine/resistance/client.json",
	"engine/resource/client.json",
	"ui/client-art.zip",
	"ui/client-data.json",
	"ui/ggg-tree.zip",
	"ui/warbringer.webp",
}

type Manifest struct {
	Schema   int               `json:"schema"`
	Version  version           `json:"version"`
	Previous string            `json:"previousTree"`
	Counts   map[string]int    `json:"counts"`
	SHA256   map[string]string `json:"sha256"`
}

func transfer(root *os.Root, name string, dest io.Writer) (string, error) {
	file, err := root.Open(name)
	if err != nil {
		return "", err
	}
	defer file.Close()
	hash := sha256.New()
	if _, err = io.Copy(io.MultiWriter(dest, hash), file); err != nil {
		return "", err
	}
	return fmt.Sprintf("%x", hash.Sum(nil)), nil
}

func Describe(dir string) (Manifest, error) {
	m := Manifest{Schema: 1, Counts: map[string]int{}, SHA256: map[string]string{}}
	root, err := os.OpenRoot(dir)
	if err != nil {
		return m, err
	}
	defer root.Close()
	for _, name := range paths {
		sum, err := transfer(root, name, io.Discard)
		if err != nil {
			return m, err
		}
		m.SHA256[name] = sum
	}
	_, old, err := Load(dir, true)
	if err != nil {
		return m, err
	}
	c, current, err := Load(dir, false)
	if err != nil {
		return m, err
	}
	m.Version = current
	m.Previous = old.Tree
	for name, entries := range c {
		m.Counts[name] = len(entries)
	}
	return m, nil
}

func (m Manifest) JSON() []byte {
	data, _ := json.MarshalIndent(m, "", "  ")
	return append(data, '\n')
}

func Verify(dir, lock string) (Manifest, error) {
	var want Manifest
	raw, err := os.ReadFile(lock)
	if err != nil {
		return want, err
	}
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	if err = decoder.Decode(&want); err != nil || !json.Valid(raw) {
		return want, fmt.Errorf("неверный манифест %s", lock)
	}
	got, err := Describe(dir)
	if err != nil {
		return got, err
	}
	for _, name := range paths {
		if got.SHA256[name] != want.SHA256[name] {
			return got, fmt.Errorf("не совпала SHA-256 %s", name)
		}
	}
	if !bytes.Equal(got.JSON(), want.JSON()) {
		return got, fmt.Errorf("отличаются версия, состав или число записей %s", dir)
	}
	return got, nil
}

func destination(name string) string {
	if path, ok := strings.CutPrefix(name, "engine/"); ok {
		return "pob2_engine/internal/domain/" + path
	}
	return "pob2_ui/assets/ggg/" + strings.TrimPrefix(name, "ui/")
}

func (m Manifest) archive(dir string, dst io.Writer) error {
	root, err := os.OpenRoot(dir)
	if err != nil {
		return err
	}
	defer root.Close()
	z := zip.NewWriter(dst)
	for _, name := range paths {
		w, err := z.CreateHeader(&zip.FileHeader{Name: destination(name), Method: zip.Store})
		if err != nil {
			return err
		}
		hash, err := transfer(root, name, w)
		if err != nil {
			return err
		}
		if hash != m.SHA256[name] {
			return fmt.Errorf("файл изменился во время упаковки %s", name)
		}
	}
	f, err := z.CreateHeader(&zip.FileHeader{Name: "release.json", Method: zip.Store})
	if err != nil {
		return err
	}
	if _, err = f.Write(m.JSON()); err != nil {
		return err
	}
	return z.Close()
}

func Pack(dir, lock, out string) error {
	m, err := Verify(dir, lock)
	if err != nil {
		return err
	}
	f, err := os.OpenFile(filepath.Clean(out), os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	if err != nil {
		return err
	}
	err = m.archive(dir, f)
	if closeErr := f.Close(); err == nil {
		err = closeErr
	}
	if err != nil {
		os.Remove(out)
	}
	return err
}
