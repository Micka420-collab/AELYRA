# La voix côté jeu, sans Unreal : ses essais, et un joueur en ligne de commande.   make -C native/voice -j4 [OUT=dossier]
# Demande libopus, 1.1.4 au moins (Debian et Ubuntu : libopus-dev). « make essais » construit tout, puis lance les essais.
OUT ?= build
CXX ?= g++
FLAGS ?= -std=c++17 -O2 -g -fno-rtti
override FLAGS += -Wall -Wextra -Wshadow -Werror -fno-exceptions -ffp-contract=off -MMD -MP -I..

VOICE := $(patsubst %,$(OUT)/%.o,seal opus_codec mouth ears rate voice headset echo post monocypher)
PROGRAMS := $(patsubst %,$(OUT)/%,voice_test ears_test headset_test voice_client)

all: $(PROGRAMS)
$(PROGRAMS): %: %.o $(VOICE)
	$(CXX) $(FLAGS) $(LDFLAGS) $^ -lopus -lpthread -o $@
$(OUT)/%.o: %.cpp
	@mkdir -p $(@D)
	$(CXX) $(FLAGS) -c $< -o $@
essais: $(OUT)/voice_test $(OUT)/ears_test $(OUT)/headset_test
	$(OUT)/voice_test ../../tests/voice/paquets.txt
	$(OUT)/ears_test
	$(OUT)/headset_test
clean:
	rm -rf $(OUT)
.PHONY: all essais clean
.PRECIOUS: $(OUT)/%.o
-include $(wildcard $(OUT)/*.d)
