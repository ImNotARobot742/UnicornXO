// Minimal stub for dart:html when running on non-web platforms (tests)
class History {
  void replaceState(Object? a, String b, String c) {}
}
class Location {
  String pathname = '/';
}
class Window {
  final history = History();
  final location = Location();
  void open(String url, String name) {}
}

final Window window = Window();