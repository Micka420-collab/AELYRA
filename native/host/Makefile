# Hôte de zone d'essai, sans Unreal.   make -C native/host -j4 [OUT=dossier] [ENGINE=dossier qui contient zone/realm.h]
# ENGINE : une autre copie du moteur de règles, pour essayer une branche du fil C++ avant sa fusion.
ENGINE ?= ..
OUT ?= build
CXX ?= g++
FLAGS ?= -std=c++17 -O2 -g -fno-rtti
override FLAGS += -Wall -Wextra -Wshadow -Werror -ffp-contract=off -MMD -MP -I$(ENGINE)

RULES := combat/combat combat/reference story/story zone/library zone/ledger zone/loot zone/realm
OBJECTS := $(RULES:%=$(OUT)/%.o) $(OUT)/my/net/zone_link.o $(patsubst %,$(OUT)/my/voice/%.o,post seal monocypher) $(OUT)/my/host.o $(OUT)/my/main.o

$(OUT)/zone_host: $(OBJECTS)
	$(CXX) $(FLAGS) $(LDFLAGS) $^ -o $@
$(RULES:%=$(OUT)/%.o): $(OUT)/%.o: $(ENGINE)/%.cpp
	@mkdir -p $(@D)
	$(CXX) $(FLAGS) -c $< -o $@
$(OUT)/my/net/%.o: ../net/%.cpp
	@mkdir -p $(@D)
	$(CXX) $(FLAGS) -c $< -o $@
$(OUT)/my/voice/%.o: ../voice/%.cpp
	@mkdir -p $(@D)
	$(CXX) $(FLAGS) -c $< -o $@
$(OUT)/my/%.o: %.cpp
	@mkdir -p $(@D)
	$(CXX) $(FLAGS) -c $< -o $@
clean:
	rm -rf $(OUT)
.PHONY: clean
-include $(OBJECTS:.o=.d)
