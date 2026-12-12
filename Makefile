NAME     := framejamb
APP_ID   := io.github.jeffreyjwinn.Framejamb
VERSION  := $(shell sed -n 's/^__version__ = "\(.*\)"/\1/p' framejamb/__init__.py)
PREFIX   ?= /usr/local
DESTDIR  ?=
BINDIR    = $(PREFIX)/bin
DATADIR   = $(PREFIX)/share
PKGDATA   = $(DATADIR)/$(NAME)
PYTHON   ?= python3
EXT_UUID := framejamb@jeffreyjwinn.github.io
# Cinnamon only looks for extensions in ~/.local/share/cinnamon and
# /usr/share/cinnamon, and for System Settings pages only in the latter.
CINNAMONDIR ?= $(if $(filter $(HOME)/%,$(PREFIX)),$(DATADIR)/cinnamon,/usr/share/cinnamon)
EXTDIR    = $(CINNAMONDIR)/extensions/$(EXT_UUID)
CS_MODDIR = /usr/share/cinnamon/cinnamon-settings/modules

DEB_ARCH  = all
DEB_DIR   = build/deb
DEB_FILE  = dist/$(NAME)_$(VERSION)_$(DEB_ARCH).deb

SOURCES   = $(wildcard framejamb/*.py)

.PHONY: all test install uninstall deb lint clean run

all: test

run:
	$(PYTHON) -m framejamb

test:
	$(PYTHON) -m unittest discover -s tests

install:
	install -d $(DESTDIR)$(PKGDATA)/framejamb
	install -m 644 $(SOURCES) $(DESTDIR)$(PKGDATA)/framejamb/
	install -d $(DESTDIR)$(BINDIR)
	sed 's|@PKGDATADIR@|$(PKGDATA)|' packaging/framejamb.in > $(DESTDIR)$(BINDIR)/$(NAME)
	chmod 755 $(DESTDIR)$(BINDIR)/$(NAME)
	install -d $(DESTDIR)$(DATADIR)/applications
	sed 's|^Exec=framejamb|Exec=$(BINDIR)/$(NAME)|' data/$(APP_ID).desktop > $(DESTDIR)$(DATADIR)/applications/$(APP_ID).desktop
	chmod 644 $(DESTDIR)$(DATADIR)/applications/$(APP_ID).desktop
	install -Dm 644 data/$(APP_ID).metainfo.xml $(DESTDIR)$(DATADIR)/metainfo/$(APP_ID).metainfo.xml
	install -Dm 644 data/$(APP_ID).svg          $(DESTDIR)$(DATADIR)/icons/hicolor/scalable/apps/$(APP_ID).svg
	install -d $(DESTDIR)$(DATADIR)/man/man1
	gzip -9n < man/$(NAME).1 > $(DESTDIR)$(DATADIR)/man/man1/$(NAME).1.gz
	chmod 644 $(DESTDIR)$(DATADIR)/man/man1/$(NAME).1.gz
	install -d $(DESTDIR)$(EXTDIR)
	install -m 644 cinnamon/extension/extension.js $(DESTDIR)$(EXTDIR)/
	sed -e 's|@BINDIR@|$(BINDIR)|' -e 's|@VERSION@|$(VERSION)|' cinnamon/extension/metadata.json.in > $(DESTDIR)$(EXTDIR)/metadata.json
	chmod 644 $(DESTDIR)$(EXTDIR)/metadata.json
ifeq ($(CINNAMONDIR),/usr/share/cinnamon)
	install -d $(DESTDIR)$(CS_MODDIR)
	sed 's|@BINDIR@|$(BINDIR)|' cinnamon/settings/cs_framejamb.py.in > $(DESTDIR)$(CS_MODDIR)/cs_framejamb.py
	chmod 644 $(DESTDIR)$(CS_MODDIR)/cs_framejamb.py
else
	@echo "note: System Settings only loads pages from $(CS_MODDIR);"
	@echo "      install with PREFIX=/usr (or the .deb) to get the Framejamb entry there."
endif

uninstall:
	rm -rf $(DESTDIR)$(PKGDATA)
	rm -f $(DESTDIR)$(BINDIR)/$(NAME) \
	      $(DESTDIR)$(DATADIR)/applications/$(APP_ID).desktop \
	      $(DESTDIR)$(DATADIR)/metainfo/$(APP_ID).metainfo.xml \
	      $(DESTDIR)$(DATADIR)/icons/hicolor/scalable/apps/$(APP_ID).svg \
	      $(DESTDIR)$(DATADIR)/man/man1/$(NAME).1.gz
	rm -rf $(DESTDIR)$(EXTDIR)
ifeq ($(CINNAMONDIR),/usr/share/cinnamon)
	rm -f $(DESTDIR)$(CS_MODDIR)/cs_framejamb.py
endif

# A binary .deb built without root (dpkg-deb --root-owner-group).
deb: test
	rm -rf $(DEB_DIR)
	$(MAKE) install DESTDIR=$(CURDIR)/$(DEB_DIR) PREFIX=/usr
	install -d $(DEB_DIR)/usr/share/doc/$(NAME)
	install -m 644 packaging/copyright $(DEB_DIR)/usr/share/doc/$(NAME)/copyright
	gzip -9n < packaging/changelog.Debian > $(DEB_DIR)/usr/share/doc/$(NAME)/changelog.gz
	chmod 644 $(DEB_DIR)/usr/share/doc/$(NAME)/changelog.gz
	install -d $(DEB_DIR)/DEBIAN
	sed -e 's|@VERSION@|$(VERSION)|' -e 's|@ARCH@|$(DEB_ARCH)|' \
	    -e "s|@SIZE@|$$(du -sk --exclude=DEBIAN $(DEB_DIR) | cut -f1)|" \
	    packaging/control.in > $(DEB_DIR)/DEBIAN/control
	cd $(DEB_DIR) && find usr -type f -exec md5sum {} + | sort -k2 > DEBIAN/md5sums
	mkdir -p dist
	dpkg-deb --root-owner-group -Zxz --build $(DEB_DIR) $(DEB_FILE)
	@echo "built $(DEB_FILE)"

lint: deb
	lintian --tag-display-limit 0 $(DEB_FILE)

clean:
	rm -rf build dist tests/__pycache__ framejamb/__pycache__
