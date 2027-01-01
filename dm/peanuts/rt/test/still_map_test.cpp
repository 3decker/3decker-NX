// Which Map widgets are still pictures (IsStillPictureMap): those are redrawn when a value changes, every other map at about
// 15 Hz. The cases are those of still_picture_map.cpp in Eden Duo's pull request #57 (jaumegit123, GPL-3.0-or-later).
#include <cstdio>
#include <memory>

#include "core/mods/mod_ui.h"

using namespace Core::Mods;

namespace {
int failures = 0;

void Check(bool ok, const char* what) {
    std::printf("%s: %s\n", ok ? "ok" : "FAIL", what);
    failures += ok ? 0 : 1;
}

Widget MapWithImageBind() {
    auto extras = std::make_shared<MapWidgetExtras>();
    extras->image_bind = "map.image";
    Widget w;
    w.type = WidgetType::Map;
    w.map_extras = extras;
    return w;
}
} // namespace

int main() {
    Widget plain;
    plain.type = WidgetType::Map;
    MapArea area;
    StateSnapshot snapshot;
    Check(!IsStillPictureMap(plain, area, snapshot), "a geometry map animates");
    area.image = "map.png";
    Check(IsStillPictureMap(plain, area, snapshot), "an area's own image is a still picture");
    area.image.clear();

    const Widget bound = MapWithImageBind();
    Check(!IsStillPictureMap(bound, area, snapshot), "an image_bind text that is not published yet is no picture");
    snapshot.texts["map.image"] = "";
    Check(!IsStillPictureMap(bound, area, snapshot), "an empty image_bind text is no picture");
    snapshot.texts["map.image"] = "module:map";
    Check(IsStillPictureMap(bound, area, snapshot), "a published image_bind picture is a still picture");

    {
        MapArea a;
        a.markers.emplace_back();
        Check(!IsStillPictureMap(bound, a, snapshot), "a static marker blinks: the map animates");
    }
    {
        Widget w = MapWithImageBind();
        w.marker_icon = "player";
        Check(!IsStillPictureMap(w, area, snapshot), "the atlas player icon blinks: the map animates");
    }
    {
        Widget w = MapWithImageBind();
        w.actor_icon = "actor";
        Check(IsStillPictureMap(w, area, snapshot), "an actor icon without a position is not drawn");
        w.actor_x_bind = "actor.x";
        Check(!IsStillPictureMap(w, area, snapshot), "a roaming actor breathes: the map animates");
    }
    {
        MapArea a;
        a.dynamic_markers.emplace_back();
        Check(IsStillPictureMap(bound, a, snapshot), "a dynamic marker without a pulse is still");
        a.dynamic_markers.back().pulse.period_ms = 1000;
        Check(!IsStillPictureMap(bound, a, snapshot), "a pulsing dynamic marker animates");
    }
    std::printf("still_map_test: %s\n", failures ? "FAIL" : "OK");
    return failures ? 1 : 0;
}
