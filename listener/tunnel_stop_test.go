package listener

import (
	"context"
	"net"
	"sync"
	"testing"
	"time"

	LT "github.com/metacubex/mihomo/listener/tunnel"
)

type testTunnelSocket struct {
	closed chan struct{}
	once   sync.Once
}

func newTestTunnelSocket() *testTunnelSocket {
	return &testTunnelSocket{closed: make(chan struct{})}
}

func (s *testTunnelSocket) Accept() (net.Conn, error) {
	<-s.closed
	return nil, net.ErrClosed
}
func (s *testTunnelSocket) ReadFrom([]byte) (int, net.Addr, error) {
	<-s.closed
	return 0, nil, net.ErrClosed
}
func (s *testTunnelSocket) WriteTo([]byte, net.Addr) (int, error) { return 0, net.ErrClosed }
func (s *testTunnelSocket) Close() error {
	s.once.Do(func() { close(s.closed) })
	return nil
}
func (s *testTunnelSocket) Addr() net.Addr                   { return &net.TCPAddr{} }
func (s *testTunnelSocket) LocalAddr() net.Addr              { return &net.UDPAddr{} }
func (s *testTunnelSocket) SetDeadline(time.Time) error      { return nil }
func (s *testTunnelSocket) SetReadDeadline(time.Time) error  { return nil }
func (s *testTunnelSocket) SetWriteDeadline(time.Time) error { return nil }

type testTunnelListenConfig struct {
	tcp *testTunnelSocket
	udp *testTunnelSocket
}

func (c *testTunnelListenConfig) Listen(context.Context, string, string) (net.Listener, error) {
	return c.tcp, nil
}
func (c *testTunnelListenConfig) ListenPacket(context.Context, string, string) (net.PacketConn, error) {
	return c.udp, nil
}

func TestPatchTunnelStopClosesTCPAndUDP(t *testing.T) {
	config := &testTunnelListenConfig{tcp: newTestTunnelSocket(), udp: newTestTunnelSocket()}
	tcp, err := LT.New("127.0.0.1:1234", "example.org:443", "DIRECT", config, nil)
	if err != nil {
		t.Fatal(err)
	}
	udp, err := LT.NewUDP("127.0.0.1:1234", "example.org:443", "DIRECT", config, nil)
	if err != nil {
		_ = tcp.Close()
		t.Fatal(err)
	}
	key := "127.0.0.1:1234/example.org:443/DIRECT"
	tunnelMux.Lock()
	tunnelTCPListeners[key] = tcp
	tunnelUDPListeners[key] = udp
	tunnelMux.Unlock()
	PatchTunnel(nil, nil)
	for name, socket := range map[string]*testTunnelSocket{"tcp": config.tcp, "udp": config.udp} {
		select {
		case <-socket.closed:
		default:
			t.Errorf("%s tunnel stayed open", name)
		}
	}
	if len(tunnelTCPListeners) != 0 || len(tunnelUDPListeners) != 0 {
		t.Fatal("tunnel listener tables were not cleared")
	}
}
