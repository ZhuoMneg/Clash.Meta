//go:build android

package dns

import (
	"github.com/metacubex/mihomo/component/resolver"
)

var systemResolver systemResolverStore

func FlushCacheWithDefaultResolver() {
	resolver.ClearCache()
	resolver.ResetConnection()
}

func UpdateSystemDNS(addr []string) {
	ns := make([]NameServer, 0, len(addr))
	for _, d := range addr {
		ns = append(ns, NameServer{Addr: d})
	}

	clients := transform(ns, nil)
	systemResolver.publish(clients)
}

func (c *systemClient) getDnsClients() ([]dnsClient, error) {
	return systemResolver.snapshot(), nil
}

func (c *systemClient) ResetConnection() {
	clients, _ := c.getDnsClients()
	for _, r := range clients {
		r.ResetConnection()
	}
}
