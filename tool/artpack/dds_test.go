package main

import (
	"encoding/binary"
	"image/color"
	"os"
	"path/filepath"
	"testing"
)

func texture(format, w, h uint32, pixels ...byte) []byte {
	data := make([]byte, 148)
	copy(data, "DDS ")
	copy(data[84:], "DX10")
	for offset, n := range map[int]uint32{12: h, 16: w, 128: format} {
		binary.LittleEndian.PutUint32(data[offset:], n)
	}
	return append(data, pixels...)
}

func TestDDS(t *testing.T) {
	for _, tc := range []struct {
		data []byte
		x    int
		want color.NRGBA
	}{
		{texture(28, 1, 1, 2, 4, 8, 16), 0, color.NRGBA{2, 4, 8, 16}},
		{texture(71, 4, 1, 0, 248, 31, 0, 228, 0, 0, 0), 2, color.NRGBA{170, 0, 85, 255}},
		{texture(71, 4, 1, 31, 0, 0, 248, 228, 0, 0, 0), 3, color.NRGBA{}},
	} {
		img, err := decodeDDS(tc.data)
		if err != nil {
			t.Fatal(err)
		}
		if got := img.NRGBAAt(tc.x, 0); got != tc.want {
			t.Errorf("цвет %v вместо %v", got, tc.want)
		}
	}
}

func TestInvalidDDS(t *testing.T) {
	for _, data := range [][]byte{nil, texture(28, 1, 1), texture(71, 4, 3), texture(17, 1, 1), texture(28, 1, 1025)} {
		if _, err := decodeDDS(data); err == nil {
			t.Error("некорректная текстура принята")
		}
	}
}

func TestPackKeepsExistingFiles(t *testing.T) {
	dir := t.TempDir()
	manifest := filepath.Join(dir, "manifest.json")
	if err := os.WriteFile(manifest, []byte(`{"item/Test":"../example.dds"}`), 0600); err != nil {
		t.Fatal(err)
	}
	if pack(manifest, manifest) == nil {
		t.Fatal("допущена перезапись входного файла")
	}
	output := filepath.Join(dir, "art.zip")
	if pack(manifest, output) == nil {
		t.Fatal("допущен выход за пределы директории")
	}
	if _, err := os.Stat(output); !os.IsNotExist(err) {
		t.Error("остался неполный пакет")
	}
}
