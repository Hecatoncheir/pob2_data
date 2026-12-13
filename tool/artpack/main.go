// Команда artpack собирает архив из заранее подготовленной директории DDS.
package main

import (
	"archive/zip"
	"bytes"
	"encoding/json"
	"fmt"
	"image/png"
	"io"
	"log"
	"maps"
	"os"
	"path/filepath"
	"slices"
)

func main() {
	if len(os.Args) != 3 {
		log.Fatal("укажите путь к manifest.json и имя нового архива")
	}
	if err := pack(os.Args[1], os.Args[2]); err != nil {
		log.Fatal(err)
	}
}

func pack(index, output string) error {
	data, err := os.ReadFile(index)
	if err != nil {
		return err
	}
	var files map[string]string
	if err = json.Unmarshal(data, &files); err != nil {
		return err
	}
	if len(files) == 0 {
		return fmt.Errorf("пустой список изображений")
	}
	out, err := os.OpenFile(output, os.O_EXCL|os.O_CREATE|os.O_WRONLY, 0600)
	if err != nil {
		return err
	}
	err = writeArchive(out, filepath.Dir(index), files)
	if closeErr := out.Close(); err == nil {
		err = closeErr
	}
	if err != nil {
		os.Remove(output)
	}
	return err
}

func writeArchive(out io.Writer, dir string, files map[string]string) error {
	z := zip.NewWriter(out)
	paths := slices.Compact(slices.Sorted(maps.Values(files)))
	sprites := map[string]string{}
	for i, path := range paths {
		name := fmt.Sprintf("%04d.png", i)
		if err := addImage(z, dir, path, name); err != nil {
			return fmt.Errorf("%s: %w", path, err)
		}
		sprites[path] = name
	}
	for key, path := range files {
		files[key] = sprites[path]
	}
	data, err := json.Marshal(files)
	if err != nil {
		return err
	}
	if err := store(z, "index.json", data); err != nil {
		return err
	}
	return z.Close()
}

func addImage(z *zip.Writer, dir, path, name string) error {
	if !filepath.IsLocal(path) || filepath.Ext(path) != ".dds" {
		return fmt.Errorf("требуется локальный DDS")
	}
	data, err := os.ReadFile(filepath.Join(dir, path))
	if err != nil {
		return err
	}
	img, err := decodeDDS(data)
	if err != nil {
		return err
	}
	var buf bytes.Buffer
	if err := png.Encode(&buf, img); err != nil {
		return err
	}
	return store(z, name, buf.Bytes())
}

func store(z *zip.Writer, name string, data []byte) error {
	f, err := z.CreateHeader(&zip.FileHeader{Name: name, Method: zip.Store})
	if err != nil {
		return err
	}
	_, err = f.Write(data)
	return err
}
