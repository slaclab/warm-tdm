# Aggregate build targets for firmware releases.
# Keep this list aligned with firmware/releases.yaml.

TARGETS := \
	Rev1K325ColumnFp \
	Rev1K325ColumnInt \
	Rev1K325ColumnFp1G \
	Rev1K325ColumnInt1G \
	Rev1K325ColumnFp10G \
	Rev1K325ColumnInt10G \
	Rev1K160Row \
	Rev1K325Row

# BICEP development configurations are opt-in until hardware qualification.
DEVELOPMENT_TARGETS := \
	BicepK325ColumnInt1G \
	BicepK325ColumnInt \
	BicepK325Row

SUBTARGET ?= prom
JOBS ?=

.PHONY: all list list-development report clean $(TARGETS) $(DEVELOPMENT_TARGETS)

all: $(TARGETS)

list:
	@printf '%s\n' $(TARGETS)

list-development:
	@printf '%s\n' $(DEVELOPMENT_TARGETS)

# Parallel build of every target with a pass/fail summary + per-target logs,
# where a failure in one target is easy to spot. Delegates to build_release.sh
# (the single source of that summary logic) over this Makefile's TARGETS.
# --force so it runs on a dirty dev tree like `all` does (images get a -dirty
# git stamp); use build_release.sh directly, without --force, for real releases.
# Cap concurrency with e.g. `make report JOBS=4`.
report:
	@./build_release.sh --targets "$(TARGETS)" -t "$(SUBTARGET)" --force $(if $(strip $(JOBS)),-j $(JOBS),)

$(TARGETS) $(DEVELOPMENT_TARGETS):
	cd $@ && $(MAKE) $(SUBTARGET)

clean:
	@for target in $(TARGETS); do \
		(cd $$target && $(MAKE) clean) || exit $$?; \
	done
