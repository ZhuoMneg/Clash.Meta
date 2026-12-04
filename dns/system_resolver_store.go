package dns

import "sync"

type systemResolverStore struct {
	mu      sync.RWMutex
	clients []dnsClient
}

func (s *systemResolverStore) publish(clients []dnsClient) {
	s.mu.Lock()
	s.clients = clients
	s.mu.Unlock()
}

func (s *systemResolverStore) snapshot() []dnsClient {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return s.clients
}
