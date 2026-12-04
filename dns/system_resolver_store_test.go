package dns

import (
	"sync"
	"testing"
)

func TestSystemResolverConcurrentPublishAndRead(t *testing.T) {
	var store systemResolverStore
	first := &answeringClient{address: "first"}
	second := &answeringClient{address: "second"}
	store.publish([]dnsClient{first})
	previous := store.snapshot()

	var workers sync.WaitGroup
	workers.Add(3)
	go func() {
		defer workers.Done()
		for i := 0; i < 1000; i++ {
			store.publish([]dnsClient{second})
			store.publish([]dnsClient{first})
		}
	}()
	for i := 0; i < 2; i++ {
		go func() {
			defer workers.Done()
			for j := 0; j < 1000; j++ {
				clients := store.snapshot()
				if len(clients) != 1 || (clients[0] != first && clients[0] != second) {
					t.Errorf("invalid resolver snapshot: %v", clients)
					return
				}
			}
		}()
	}
	workers.Wait()
	if len(previous) != 1 || previous[0] != first {
		t.Fatal("publishing replaced an earlier snapshot in place")
	}
}
