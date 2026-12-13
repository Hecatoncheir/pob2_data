// Package pipeline запускает один и тот же локальный генератор из CLI и MCP.
package pipeline

import (
	"context"
	"os/exec"
	"time"
)

func Command(ctx context.Context, root string, args ...string) *exec.Cmd {
	cmd := exec.CommandContext(ctx, "python3", append([]string{"-B", "tool/prepare.py"}, args...)...)
	cmd.Dir = root
	cmd.WaitDelay = 2 * time.Second
	return cmd
}
