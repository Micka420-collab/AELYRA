# Essais du contrat et des deux liens, sans Unreal.   make -C native/net -j4 check [OUT=dossier]
# Deux fois chacun : par g++ qui surveille la mémoire et les calculs indéfinis, puis par clang++ avec les calculs flottants les moins
# stricts, ceux qu'un moteur de jeu se permet.
OUT ?= build
T := ../../tests/net
STRICT := g++ -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all
RAPIDE := clang++ -O3 -ffast-math -Wno-nan-infinity-disabled
ESSAIS := witness proof zone_link client_link dossier
SOURCES := $(wildcard *.h *.cpp $(T)/*.h $(T)/witness.txt)
STD := -std=c++17
%/witness.ok: STD := -std=c++20
%/witness.ok: ARGS := $(T)/witness.txt
%/zone_link.ok: MORE := zone_link.cpp
%/client_link.ok: MORE := client_link.cpp
# Le dossier se joue dans le vrai moteur de zone, compilé une fois par façon. Le moteur, lui, exige des calculs stricts partout.
MOTEUR := net/dossier.o $(patsubst ../%.cpp,%.o,$(filter-out %_test.cpp %/bench.cpp,$(wildcard ../combat/*.cpp ../story/*.cpp ../zone/*.cpp)))
%/dossier.ok: ARGS := ../../design/data $(T)
%/dossier.ok: MORE = -I.. $(MOTEUR:%=$(@D)/%)
$(OUT)/strict/dossier.ok: $(MOTEUR:%=$(OUT)/strict/%)
$(OUT)/rapide/dossier.ok: $(MOTEUR:%=$(OUT)/rapide/%)
essai = @mkdir -p $(@D) && $(1) $(STD) -Wall -Wextra -Werror $< $(MORE) -o $(@:.ok=) && echo "$(1:-%=)" && $(@:.ok=) $(ARGS) && touch $@

check: $(ESSAIS:%=$(OUT)/strict/%.ok) $(ESSAIS:%=$(OUT)/rapide/%.ok)
$(OUT)/strict/%.ok: $(T)/%_test.cpp $(SOURCES)
	$(call essai,$(STRICT))
$(OUT)/rapide/%.ok: $(T)/%_test.cpp $(SOURCES)
	$(call essai,$(RAPIDE))
$(OUT)/strict/%.o: ../%.cpp $(wildcard ../*/*.h)
	@mkdir -p $(@D) && $(STRICT) $(STD) -Wall -Wextra -Werror -I.. -c $< -o $@
$(OUT)/rapide/net/%.o: ../net/%.cpp $(wildcard ../*/*.h)
	@mkdir -p $(@D) && $(RAPIDE) $(STD) -Wall -Wextra -Werror -I.. -c $< -o $@
$(OUT)/rapide/%.o: ../%.cpp $(wildcard ../*/*.h)
	@mkdir -p $(@D) && clang++ -O2 $(STD) -Wall -Wextra -Werror -I.. -c $< -o $@
.PHONY: check
