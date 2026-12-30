# Hôte de zone d'essai, sans Unreal.   make -C native/host -j4 [OUT=dossier] [ENGINE=dossier qui contient zone/realm.h]
# Le moteur de règles vient du fil C++ : tant qu'il n'est pas dans cette branche, ENGINE désigne une copie de la sienne.
ENGINE ?= ..
OUT ?= build
CXX ?= g++
FLAGS ?= -std=c++17 -O2 -g -fno-rtti
override FLAGS += -Wall -Wextra -Wshadow -Werror -ffp-contract=off -MMD -MP -I$(ENGINE)

RULES := combat/combat combat/reference story/story zone/library zone/ledger zone/loot zone/realm
OBJECTS := $(RULES:%=$(OUT)/%.o) $(OUT)/my/net/zone_link.o $(OUT)/my/host.o $(OUT)/my/main.o

$(OUT)/zone_host: $(OBJECTS)
	$(CXX) $(FLAGS) $(LDFLAGS) $^ -o $@
$(RULES:%=$(OUT)/%.o): $(OUT)/%.o: $(ENGINE)/%.cpp
	@mkdir -p $(@D)
	$(CXX) $(FLAGS) -c $< -o $@
$(OUT)/my/net/%.o: ../net/%.cpp
	@mkdir -p $(@D)
	$(CXX) $(FLAGS) -c $< -o $@
$(OUT)/my/%.o: %.cpp
	@mkdir -p $(@D)
	$(CXX) $(FLAGS) -c $< -o $@
clean:
	rm -rf $(OUT)
.PHONY: clean
-include $(OBJECTS:.o=.d)
