package main

import (
	"encoding/binary"
	"fmt"
	"image"
	"image/color"
)

// В проверенном снимке используются только DX10 RGBA8 и BC1 без sRGB.
func decodeDDS(data []byte) (*image.NRGBA, error) {
	if len(data) < 148 || string(data[:4]) != "DDS " || string(data[84:88]) != "DX10" {
		return nil, fmt.Errorf("ожидался заголовок DDS DX10")
	}
	u32 := func(i int) int { return int(binary.LittleEndian.Uint32(data[i:])) }
	w, h := u32(16), u32(12)
	if w <= 0 || h <= 0 || w > 1024 || h > 1024 {
		return nil, fmt.Errorf("некорректный размер %d×%d", w, h)
	}
	img := image.NewNRGBA(image.Rect(0, 0, w, h))
	pixels := data[148:]
	switch u32(128) {
	case 28:
		if len(pixels) < len(img.Pix) {
			return nil, fmt.Errorf("неполное изображение RGBA8")
		}
		copy(img.Pix, pixels)
	case 71:
		if err := decodeBlocks(img, pixels); err != nil {
			return nil, err
		}
	default:
		return nil, fmt.Errorf("неизвестный формат DXGI %d", u32(128))
	}
	return img, nil
}

func decodeBlocks(img *image.NRGBA, src []byte) error {
	for y := 0; y < img.Rect.Dy(); y += 4 {
		for x := 0; x < img.Rect.Dx(); x += 4 {
			if len(src) < 8 {
				return fmt.Errorf("неполное изображение BC1")
			}
			drawBlock(img, x, y, src[:8])
			src = src[8:]
		}
	}
	return nil
}

func rgb565(v uint16) color.NRGBA {
	r, g, b := uint8(v>>11), uint8(v>>5&63), uint8(v&31)
	return color.NRGBA{R: r<<3 | r>>2, G: g<<2 | g>>4, B: b<<3 | b>>2, A: 255}
}

func blend(a, b color.NRGBA, weight int) color.NRGBA {
	part := func(x, y uint8) uint8 { return uint8((int(x)*weight + int(y)) / (weight + 1)) }
	return color.NRGBA{R: part(a.R, b.R), G: part(a.G, b.G), B: part(a.B, b.B), A: 255}
}

func drawBlock(img *image.NRGBA, x, y int, block []byte) {
	a, b := binary.LittleEndian.Uint16(block), binary.LittleEndian.Uint16(block[2:])
	colors := [4]color.NRGBA{rgb565(a), rgb565(b)}
	if a > b {
		colors[2] = blend(colors[0], colors[1], 2)
		colors[3] = blend(colors[1], colors[0], 2)
	} else {
		colors[2] = blend(colors[0], colors[1], 1)
	}
	indices := binary.LittleEndian.Uint32(block[4:])
	for i := range 16 {
		img.SetNRGBA(x+i%4, y+i/4, colors[indices&3])
		indices >>= 2
	}
}
