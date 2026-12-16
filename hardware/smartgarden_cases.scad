// SmartGarden Pi cases: Raspberry Pi, USB relay + pump socket, ADS1115.
// Copyright 2026 dertown. Apache License 2.0.
//
// Choose a part, press F6, then File > Export > STL. All sizes in mm.
// Every part prints without supports in the position shown.

/* [Part] */
part = "pi_base"; // [pi_base, pi_lid, pi_hat_lid, relay_base, relay_lid, ads_base, ads_lid]
pi = "pi4"; // [pi3, pi4, pi5]

/* [Fit: change these if parts are too tight or too loose] */
// Gap between lid and base
clearance = 0.25;
// Hole that an M3 screw cuts its own thread into
m3_pilot = 2.7;
// Hole that an M2.5 screw cuts its own thread into
m25_pilot = 2.2;

/* [Tall Pi lid, for a Grove Base Hat] */
// Extra height for the HAT, its plugs and the bend in the cables
hat_extra = 18;

/* [Relay box: measure your boards] */
relay_box_length = 70;
relay_lane = 20;
socket_lane = 24;
relay_box_height = 26;

/* [ADS1115 box: measure your board] */
ads_board = [28.5, 18.5];
ads_box = [54, 38, 27];

/* [Hidden] */
wall = 2;
floor_h = 2;
lid_h = 2;
ear_r = 4;
screw_depth = 14;
eps = 0.01;
$fn = 48;

// ------------------------------------------------------------ shared shapes
// A box's cavity runs from [0, 0] to [size.x, size.y]. The floor is at z = 0 to
// floor_h. Screw ears sit outside the two long walls.

function rim(size) = floor_h + size.z;
function ears(size) = [for (x = [0.5, size.x - 3.5], y = [-wall - ear_r + 1, size.y + wall + ear_r - 1]) [x, y]];

module outline(size) {
    offset(3) translate([3 - wall, 3 - wall]) square([size.x + 2 * wall - 6, size.y + 2 * wall - 6]);
    for (e = ears(size)) hull() {
        translate(e) circle(ear_r);
        translate([e.x, e.y < 0 ? -wall / 2 : size.y + wall / 2]) square([2 * ear_r, wall - eps], center = true);
    }
}

module box(size) {
    difference() {
        linear_extrude(rim(size)) outline(size);
        translate([0, 0, floor_h]) linear_extrude(size.z + 1) offset(1) offset(-1) square([size.x, size.y]);
        for (e = ears(size)) translate([e.x, e.y, rim(size) - screw_depth]) cylinder(d = m3_pilot, h = screw_depth + 1);
    }
}

// An opening is [side, from, to, bottom, top]. side is "x0", "x1", "y0" or "y1".
// The base is cut from bottom up to its rim so that parts drop straight in. The
// lid has a matching tab that closes the cut again above "top".
module on_side(side, size, from, to, z0, z1, extra) {
    if (side == "x0") translate([-wall - extra, from, z0]) cube([wall + 2 * extra, to - from, z1 - z0]);
    if (side == "x1") translate([size.x - extra, from, z0]) cube([wall + 2 * extra, to - from, z1 - z0]);
    if (side == "y0") translate([from, -wall - extra, z0]) cube([to - from, wall + 2 * extra, z1 - z0]);
    if (side == "y1") translate([from, size.y - extra, z0]) cube([to - from, wall + 2 * extra, z1 - z0]);
}

module openings(size, list) {
    for (o = list) on_side(o[0], size, o[1], o[2], o[3], rim(size) + 1, 0.5);
}

// The lid, drawn upside down: its outside is on the print bed at z = 0.
module lid(size, list) {
    inner = clearance + 1.4;
    translate([0, size.y, rim(size) + lid_h]) rotate([180, 0, 0]) lid_in_place(size, list, inner);
}

module lid_in_place(size, list, inner = clearance + 1.4) {
    difference() {
        translate([0, 0, rim(size)]) linear_extrude(lid_h) outline(size);
        for (e = ears(size)) translate([e.x, e.y, rim(size) - 1]) cylinder(d = 3.4, h = lid_h + 2);
    }
    // lip that keeps the lid in place
    translate([0, 0, rim(size) - 2]) linear_extrude(2 + eps) difference() {
        translate([clearance, clearance]) offset(1) offset(-1) square([size.x - 2 * clearance, size.y - 2 * clearance]);
        translate([inner, inner]) square([size.x - 2 * inner, size.y - 2 * inner]);
    }
    // tabs that close the openings, joined to the lip
    for (o = list) if (o[4] < rim(size)) {
        side = o[0];
        a = o[1] + clearance;
        b = o[2] - clearance;
        on_side(side, size, a, b, o[4], rim(size) + eps, 0);
        low = max(o[4], rim(size) - 2);
        if (side == "x0") translate([-eps, a, low]) cube([inner, b - a, rim(size) - low + eps]);
        if (side == "x1") translate([size.x - inner, a, low]) cube([inner + eps, b - a, rim(size) - low + eps]);
        if (side == "y0") translate([a, -eps, low]) cube([b - a, inner, rim(size) - low + eps]);
        if (side == "y1") translate([a, size.y - inner, low]) cube([b - a, inner + eps, rim(size) - low + eps]);
    }
}

// A lid with extra room under it, also drawn upside down. The screws go down deep
// holes, so the same M3 x 10 screws fit.
module tall_lid(size, list, extra) {
    inner = clearance + 1.4;
    top = rim(size) + extra;
    translate([0, size.y, top + lid_h]) rotate([180, 0, 0]) difference() {
        union() {
            lid_in_place(size, list, inner);
            translate([0, 0, rim(size)]) linear_extrude(extra + lid_h) outline(size);
        }
        // the room inside, wider above the lip
        translate([inner, inner, rim(size) - 3]) cube([size.x - 2 * inner, size.y - 2 * inner, 5 + eps]);
        hull() {
            translate([inner, inner, rim(size) + 2]) cube([size.x - 2 * inner, size.y - 2 * inner, eps]);
            translate([0, 0, rim(size) + 2 + inner]) cube([size.x, size.y, extra - 2 - inner]);
        }
        for (e = ears(size)) {
            translate([e.x, e.y, rim(size) - 1]) cylinder(d = 3.4, h = extra + lid_h + 2);
            translate([e.x, e.y, rim(size) + 3]) cylinder(d = 6.4, h = extra + lid_h);
        }
        // cables out, above the gap in the base
        on_side("y1", size, b(24), b(38), rim(size) - 3, rim(size) + 6, inner + 1);
        vents("y1", size, 43, 74, rim(size) + 5, top - 3);
        vents("y0", size, 12, 74, rim(size) + 5, top - 3);
    }
}

// Upright air slots. They are in the walls, not the lid, so that drips run off.
module vents(side, size, from, to, z0, z1) {
    count = floor((to - from + 3) / 5);
    for (i = [0 : count - 1]) on_side(side, size, from + i * 5, from + i * 5 + 2, z0, z1, 0.5);
}

// Two slots in the floor for a cable tie up to 4 mm wide.
module tie_slots(center, width) {
    for (s = [-1, 1]) translate([center.x - 2.25, center.y + s * width / 2 - 1, -1]) cube([4.5, 2, floor_h + 2]);
}
// Groove under the floor, so the tie does not lift the box off the table.
module tie(center, width) {
    tie_slots(center, width);
    translate([center.x - 2.25, center.y - width / 2, -eps]) cube([4.5, width, 1]);
}

// ------------------------------------------------------------ Raspberry Pi
// Port positions are from Raspberry Pi's mechanical drawings. The board's
// lower left corner is at [gap, gap]; "b" turns a board position into a box one.
gap = 0.75;
standoff = 4;
board_h = 1.6;
pi_size = [85 + 2 * gap, 56 + 2 * gap, standoff + board_h + 24];
board_z = floor_h + standoff; // underside of the board
top_z = board_z + board_h; // top of the board
function b(v) = v + gap;

// Ports on the long side, sized for the plug's plastic body: [from, to, bottom].
// Power, HDMI and (not on a Pi 5) audio.
pi_ports = pi == "pi3" ? [[4.2, 17, -2.5], [20.5, 43.5, -2.5], [48.5, 58.5, -1.5]]
    : pi == "pi4" ? [[4.7, 17.7, -2.5], [20, 45.5, -2.5], [49, 59, -1.5]]
    : [[4.7, 17.7, -2.5], [19.8, 45.2, -2.5]];
pi_port_top = pi == "pi3" ? 9.5 : pi == "pi4" ? 8 : 6.5;

pi_openings = concat(
    [["x1", b(0.5), b(55.5), top_z - 0.5, top_z + 17]], // network and USB
    [["y1", b(24), b(38), rim(pi_size) - 5, rim(pi_size)]], // sensor wires
    // Above the ports on the long side, one wide gap that a single lid tab closes.
    // The posts between the ports stay short, so they do not snap off.
    [["y0", b(pi_ports[0][0]), b(pi_ports[len(pi_ports) - 1][1]), top_z + pi_port_top, top_z + pi_port_top]]);

pi_lights = pi == "pi5" ? [13.3] : [7.9, 11.6];

module pi_base() {
    difference() {
        union() {
            box(pi_size);
            for (x = [3.5, 61.5], y = [3.5, 52.5]) translate([b(x), b(y), floor_h - eps]) cylinder(d = 6, h = standoff + eps);
        }
        for (x = [3.5, 61.5], y = [3.5, 52.5]) translate([b(x), b(y), 0.8]) cylinder(d = m25_pilot, h = 20);
        openings(pi_size, pi_openings);
        for (p = pi_ports) on_side("y0", pi_size, b(p[0]), b(p[1]), top_z + p[2], top_z + pi_port_top + 1, 0.5);
        // microSD card: slot in the wall, and a gap in the floor for a finger
        translate([-wall - 1, b(21), -1]) cube([wall + 10, 14, floor_h + 1.5]);
        translate([-wall - 1, b(21), -1]) cube([wall + 1.5, 14, board_z + 1.2]);
        for (y = pi_lights) translate([-wall - 1, b(y), top_z + 1]) rotate([0, 90, 0]) cylinder(d = 2.2, h = wall + 2);
        if (pi == "pi5") translate([-wall - 1, b(18.4), top_z + 2]) rotate([0, 90, 0]) cylinder(d = 4, h = wall + 2); // power button
        vents("y1", pi_size, 12, 22, top_z + 6, rim(pi_size) - 4);
        vents("y1", pi_size, 43, 74, top_z + 6, rim(pi_size) - 4);
        vents("x0", pi_size, 8, 50, top_z + 8, rim(pi_size) - 4);
        // cool air in through the floor
        for (x = [18 : 6 : 72]) translate([x, 18, -1]) cube([2.5, 22, floor_h + 2]);
    }
}

// ------------------------------------------------------------ relay and pump socket
// The relay lies in the lower lane with its USB plug through the x0 wall. The
// female screw-terminal adapter lies in the upper lane, facing out of the x1 wall.
divider = 2;
relay_size = [relay_box_length, relay_lane + divider + socket_lane, relay_box_height];
relay_y = relay_lane / 2;
socket_y = relay_lane + divider + socket_lane / 2;

relay_openings = [
    ["x0", relay_y - 7.5, relay_y + 7.5, floor_h, floor_h + 10], // relay's USB plug
    ["x1", socket_y - 10, socket_y + 10, floor_h, floor_h + 13], // pump's USB plug
    ["x0", socket_y - 4, socket_y + 4, floor_h + 4, floor_h + 9], // 5 V from the charger
];

module relay_base() {
    difference() {
        union() {
            box(relay_size);
            // low divider, with a gap at each end for the wires
            translate([14, relay_lane, floor_h - eps]) cube([relay_size.x - 32, divider, 8]);
        }
        openings(relay_size, relay_openings);
        for (x = [14, 36]) tie([x, relay_y], relay_lane - 2);
        for (x = [relay_size.x - 12, relay_size.x - 34]) tie([x, socket_y], socket_lane - 2);
        tie([7, socket_y], 10); // holds the charger wires
        vents("y0", relay_size, 18, 50, floor_h + 12, rim(relay_size) - 4);
    }
}

// ------------------------------------------------------------ ADS1115
ads_origin = [(ads_box.x - ads_board.x) / 2, (ads_box.y - ads_board.y) / 2];
ads_openings = [
    ["x0", ads_box.y / 2 - 6, ads_box.y / 2 + 6, floor_h + 4, floor_h + 9], // to the Pi
    ["x1", ads_box.y / 2 - 7, ads_box.y / 2 + 7, floor_h + 4, floor_h + 10], // to the sensors
];

module ads_base() {
    difference() {
        union() {
            box(ads_box);
            // rests under the board's ends, clear of the solder joints
            translate([ads_origin.x, ads_origin.y, floor_h - eps]) {
                for (x = [0, ads_board.x - 2]) translate([x, 0, 0]) cube([2, ads_board.y, 3]);
                // corner posts
                for (x = [-1.8, ads_board.x + 0.3], y = [0, ads_board.y - 4]) translate([x, y, 0]) cube([1.5, 4, 6]);
                for (x = [0, ads_board.x - 4], y = [-1.8, ads_board.y + 0.3]) translate([x, y, 0]) cube([4, 1.5, 6]);
            }
        }
        openings(ads_box, ads_openings);
        for (x = [6, ads_box.x - 6]) tie([x, ads_box.y / 2], 14); // strain relief
    }
}

// ------------------------------------------------------------ choose
if (part == "pi_base") pi_base();
if (part == "pi_lid") lid(pi_size, pi_openings);
if (part == "pi_hat_lid") tall_lid(pi_size, pi_openings, hat_extra);
if (part == "relay_base") relay_base();
if (part == "relay_lid") lid(relay_size, relay_openings);
if (part == "ads_base") ads_base();
if (part == "ads_lid") lid(ads_box, ads_openings);
