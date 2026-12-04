package geodata

import (
	"fmt"

	"github.com/metacubex/mihomo/component/geodata/router"
	"github.com/metacubex/mihomo/component/mmdb"
	C "github.com/metacubex/mihomo/constant"
)

// Validation uses the candidate's settings and private caches for the local Geo assets.
type Validation struct {
	dat     bool
	loader  string
	matcher string
	cache   *matcherCache
	files   map[string]string
}

func NewValidation(dat bool, loader, matcher string) *Validation {
	return &Validation{
		dat:     dat,
		loader:  loaderName(loader),
		matcher: siteMatcherName(matcher),
		cache:   newMatcherCache(),
		files:   make(map[string]string),
	}
}

func (v *Validation) file(name string) (string, error) {
	if file := v.files[name]; file != "" {
		return file, nil
	}
	file, err := C.Path.GeoFileName(name)
	if err != nil {
		return "", err
	}
	if file == "" {
		return "", fmt.Errorf("missing Geo database: %s", name)
	}
	switch name {
	case "geoip.metadb", "ASN.mmdb":
		if !mmdb.Verify(C.Path.GetAssetLocation(file)) {
			return "", fmt.Errorf("invalid Geo database: %s", file)
		}
	}
	v.files[name] = file
	return file, nil
}

func (v *Validation) CheckASN() error {
	_, err := v.file("ASN.mmdb")
	return err
}

func (v *Validation) CheckIP(country string) error {
	if !v.dat {
		_, err := v.file("geoip.metadb")
		return err
	}
	file, err := v.file("GeoIP.dat")
	if err != nil {
		return err
	}
	read := func(code string) ([]*router.CIDR, error) {
		loader, err := GetGeoDataLoader(v.loader)
		if err != nil {
			return nil, err
		}
		return loader.LoadIPByPath(file, code)
	}
	if _, err := v.cache.loadIP("CN", read); err != nil {
		return err
	}
	_, err = v.cache.loadIP(country, read)
	return err
}

func (v *Validation) CheckSite(country string) error {
	file, err := v.file("GeoSite.dat")
	if err != nil {
		return err
	}
	read := func(code string) ([]*router.Domain, error) {
		loader, err := GetGeoDataLoader(v.loader)
		if err != nil {
			return nil, err
		}
		return loader.LoadSiteByPath(file, code)
	}
	if _, err := v.cache.loadSite("CN", v.matcher, read); err != nil {
		return err
	}
	_, err = v.cache.loadSite(country, v.matcher, read)
	return err
}
