#pragma once
#include <Arduino.h>
#include <functional>
#include <map>
#include <vector>
enum HTTPMethod { HTTP_ANY, HTTP_GET, HTTP_POST }; enum { UPLOAD_FILE_START, UPLOAD_FILE_WRITE, UPLOAD_FILE_END, UPLOAD_FILE_ABORTED };
struct HTTPUpload { int status; String filename; size_t totalSize = 0, currentSize = 0; uint8_t buf[1436]; };
struct WebServer {
  using F = std::function<void()>; struct R { HTTPMethod m; F f, up; }; std::map<std::string, R> routes; std::map<std::string, String> args, heads; HTTPUpload u;
  int code = 0; std::string type, out, disposition;
  struct Client { WebServer* s; size_t write(const uint8_t* b, size_t n) { s->out.append((const char*)b, n); return n; } };
  WebServer(int) {} void on(const char* p, F f) { on(p, HTTP_ANY, f); } void on(const char* p, HTTPMethod m, F f, F up = nullptr) { routes[m == HTTP_POST ? std::string("POST ") + p : std::string(p)] = {m, f, up}; }
  bool hasArg(const char* a) { return args.count(a); } String arg(const char* a) { return args.count(a) ? args[a] : String(); } String header(const char* a) { return heads.count(a) ? heads[a] : String(); }
  void sendHeader(const char* k, const String& v) { if (!strcmp(k, "Content-Disposition")) disposition = v; } void setContentLength(size_t) {}
  void send(int c, const char* t, const String& b) { code = c; type = t; out = b; } void send_P(int c, const char* t, const char* b) { send(c, t, b); }
  Client client() { return {this}; } HTTPUpload& upload() { return u; }
};
