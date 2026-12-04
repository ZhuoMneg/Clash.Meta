package tunnel

import (
	"sync"
	"testing"

	C "github.com/metacubex/mihomo/constant"
)

func TestRulesConcurrentUpdateAndSnapshot(t *testing.T) {
	configMux.RLock()
	previousRules, previousSubRules, previousProviders := rules, subRules, ruleProviders
	configMux.RUnlock()
	t.Cleanup(func() { UpdateRules(previousRules, previousSubRules, previousProviders) })

	var workers sync.WaitGroup
	workers.Add(2)
	go func() {
		defer workers.Done()
		for i := 0; i < 1000; i++ {
			UpdateRules([]C.Rule{}, nil, nil)
		}
	}()
	go func() {
		defer workers.Done()
		for i := 0; i < 1000; i++ {
			_ = Rules()
		}
	}()
	workers.Wait()
}
