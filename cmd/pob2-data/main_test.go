package main

import "testing"

func TestInvalidArgs(t *testing.T) {
	for _, args := range [][]string{{"unknown"}, {"index"}, {"pack"}, {"compare", "--from", "a"}, {"verify", "other"}} {
		if err := run(args); err == nil {
			t.Fatalf("Ожидался отказ для %q", args)
		}
	}
}
