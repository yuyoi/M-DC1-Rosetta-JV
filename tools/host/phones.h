#pragma once
#include <vector>
struct Phones { Phones(int) {} uint32_t basses = 0; std::vector<String> said; void tell(const String&) {} void tellBass(const String& s) { said.push_back(s); } void sendTXT(int, const String& s) { said.push_back(s); } };
