# FDOT vs SUMO signal reconciliation

FDOT points in study area: 125 · SUMO TLS: 131 (99 matched to FDOT) · match radius 50 m

Rows: MATCH 111 · FDOT_ONLY 14 · SUMO_ONLY 32 (of which on a state road: 1)


## FDOT only (14)

| status | location | SUMO TLS | dist [m] | FDOT type | FDOT roadway @ MP | note |
|---|---|---|---|---|---|---|
| FDOT_ONLY | near Archer Road / Shealy Drive |  | 124.3 | traffic signal | 26090000 @ 15.078 | no traffic_signals tag in OSM within 90 m: OSM tagging gap (nearest SUMO TLS 124.3 m) |
| FDOT_ONLY | near Archer Road / Southwest 16th Avenue |  | 140.2 | traffic signal | 26717000 @ 4.975 | probable duplicate of G054 (Archer Rd & SW 16th Ave), recorded on crossing roadway 26717000 with a 140.2 m milepost offset |
| FDOT_ONLY | near Northwest 20th Drive / West University Avenue |  | 114.3 | traffic signal | 26070068 @ 1.767 | probable duplicate of U3 (University Ave @ NW 21st Ter / SW 2nd Ave), recorded on crossing roadway 26070068 with a 114.3 m milepost offset |
| FDOT_ONLY | near Northwest 24th Street / Southwest 24th Street / West University Avenue |  | 239.7 | flashing beacon | 26070000 @ 18.288 | flashing beacon (not a stop-and-go signal); not modelled as a TLS; OSM has no signal tag here |
| FDOT_ONLY | near Northwest 26th Street / Southwest 26th Street / West University Avenue |  | 191.8 | flashing beacon | 26070000 @ 18.161 | flashing beacon (not a stop-and-go signal); not modelled as a TLS; OSM has no signal tag here |
| FDOT_ONLY | near South Main Street |  | 162.7 | traffic signal | 26020000 @ 2.065 | OSM has a signal tag 72 m away but SUMO has no TLS there: --tls.discard-simple drops signals with no conflicting vehicle streams (e.g. pedestrian-only) |
| FDOT_ONLY | near Southeast Depot Avenue |  | 438.6 | traffic signal | 26020000 @ 1.888 | no traffic_signals tag in OSM within 90 m: OSM tagging gap (nearest SUMO TLS 438.6 m) |
| FDOT_ONLY | near Southwest 10th Terrace / Southwest 16th Avenue |  | 399.8 | midblock ped signal | 26004000 @ 1.17 | no traffic_signals tag in OSM within 90 m: OSM tagging gap (nearest SUMO TLS 399.8 m) |
| FDOT_ONLY | near Southwest 16th Avenue |  | 257.4 | traffic signal | 26004000 @ 0.526 | OSM has a signal tag 3 m away but SUMO has no TLS there: --tls.discard-simple drops signals with no conflicting vehicle streams (e.g. pedestrian-only) |
| FDOT_ONLY | near Southwest 2nd Avenue |  | 109.9 | traffic signal | 26070068 @ 0.201 | probable duplicate of G033 (36th St & West University Ave), recorded on crossing roadway 26070068 with a 109.9 m milepost offset |
| FDOT_ONLY | near Southwest 2nd Avenue / Southwest 32nd Street |  | 257.5 | traffic signal | 26070068 @ 0.613 | no traffic_signals tag in OSM within 90 m: OSM tagging gap (nearest SUMO TLS 257.5 m) |
| FDOT_ONLY | near Waldo Road |  | 131.7 | traffic signal | 26050000 @ 3.457 | probable duplicate of G120 (East University Ave & SE 11th St & Waldo Rd), recorded on crossing roadway 26050000 with a 131.7 m milepost offset |
| FDOT_ONLY | near West Newberry Road |  | 76.7 | traffic signal | 26260000 @ 14.556 | probable duplicate of G003 (West Newberry Rd), recorded on crossing roadway 26260000 with a 76.7 m milepost offset |
| FDOT_ONLY | near West Newberry Road |  | 53.0 | traffic signal | 26260000 @ 14.528 | probable duplicate of G003 (West Newberry Rd), recorded on crossing roadway 26260000 with a 53.0 m milepost offset |

## SUMO only, on a state road (genuine mismatches) (1)

| status | location | SUMO TLS | dist [m] | FDOT type | FDOT roadway @ MP | note |
|---|---|---|---|---|---|---|
| SUMO_ONLY | West Newberry Rd | G002 |  |  |  | on a state road but no FDOT signal record within 50 m (nearest 77 m): FDOT inventory gap, or OSM signal tag wrong |

## SUMO only, off the State Highway System (expected: FDOT does not inventory) (31)

| status | location | SUMO TLS | dist [m] | FDOT type | FDOT roadway @ MP | note |
|---|---|---|---|---|---|---|
| SUMO_ONLY | Center Dr & McCarty Dr & Museum Rd | G063 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | Clark Butler Blvd & Plaza Blvd | G025 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | Clark Butler Blvd & SW 33rd Pl & SW 37th Blvd & Windmeadows Blvd | G028 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | Gale Lemerand Dr & Mowry Rd | G058 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | Gale Lemerand Dr & Museum Rd | G059 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | Gale Lemerand Dr & Stadium Rd | G061 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | Inner Rd & Newell Dr | G066 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | Museum Rd & Newell Dr | G065 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NE 16th Ave & NE 9th St | G115 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 10th St & NW 8th Ave | G086 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 16th Ave & NW 16th Ter | G068 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 16th Ave & NW 22nd St | G056 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 16th Ave & NW 2nd St | G097 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 16th Blvd & NW 23rd Ave & NW 43rd St | G020 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 16th Blvd & NW 41st St | G023 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 18th Ter & NW 8th Ave | G062 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 1st Pl & 62nd St | G008 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 22nd St & NW 8th Ave | G055 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 23rd Ave & NW 51st St | G015 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 23rd Ave & NW 55th St | G012 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 23rd Ave & NW 83rd St | G001 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 43rd St & NW 8th Ave | G019 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | NW 5th Ave & NW 6th St | G093 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | North Main St & 10th Ave & NE Blvd | G108 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | North Main St & 16th Ave | G107 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | SE 3rd St & SE 4th Ave | G112 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | SW 20th Ave & SW 38th Ter | G030 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | SW 20th Ave & SW 43rd St | G018 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | SW 20th Ave & SW 52nd St & SW 62nd Blvd | G014 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | SW 24th Ave & SW 43rd St | G021 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |
| SUMO_ONLY | SW 40th Blvd & SW 42nd St | G022 |  |  |  | not on the State Highway System: FDOT does not inventory it (city/county signal) |

## Matched (111)

| status | location | SUMO TLS | dist [m] | FDOT type | FDOT roadway @ MP | note |
|---|---|---|---|---|---|---|
| MATCH | 10th St & West University Ave | G087 | 26.0 | traffic signal | 26070000 @ 19.757 |  |
| MATCH | 12th St & West University Ave | G085 | 27.5 | traffic signal | 26070000 @ 19.633 |  |
| MATCH | 1st St & West University Ave | G099 | 29.1 | traffic signal | 26070000 @ 20.312 |  |
| MATCH | 2nd St & West University Ave | G098 | 28.8 | traffic signal | 26070000 @ 20.267 |  |
| MATCH | 36th St & West University Ave | G033 | 26.2 | traffic signal | 26070000 @ 17.255 |  |
| MATCH | 3rd St & West University Ave | G095 | 30.3 | traffic signal | 26070000 @ 20.187 |  |
| MATCH | 4th St & SE Williston Rd | G114 | 10.4 | traffic signal | 26050000 @ 2.118 |  |
| MATCH | 6th St & West University Ave | G092 | 29.4 | traffic signal | 26070000 @ 20.012 |  |
| MATCH | 8th St & West University Ave | G088 | 26.2 | traffic signal | 26070000 @ 19.885 |  |
| MATCH | Archer Rd & Ballpark Way & SW 23rd St | G049 | 15.0 | traffic signal | 26090000 @ 14.41 |  |
| MATCH | Archer Rd & Center Dr | G064 | 8.8 | traffic signal | 26090000 @ 15.421 |  |
| MATCH | Archer Rd & Gale Lemerand Dr | G060 | 16.1 | traffic signal | 26090000 @ 15.146 |  |
| MATCH | Archer Rd & Newell Dr | G070 | 7.1 | traffic signal | 26090000 @ 15.695 |  |
| MATCH | Archer Rd & SW 13th St & SW 9th Rd | G075 | 1.4 | traffic signal | 26090000 @ 15.916 |  |
| MATCH | Archer Rd & SW 13th St & SW 9th Rd | G075 | 2.9 | traffic signal | 26010000 @ 13.504 |  |
| MATCH | Archer Rd & SW 16th Ave | G054 | 24.2 | traffic signal | 26004000 @ 0.0 |  |
| MATCH | Archer Rd & SW 16th St | G067 | 8.7 | traffic signal | 26090000 @ 15.596 |  |
| MATCH | Archer Rd & SW 23rd Dr | G052 | 13.5 | traffic signal | 26090000 @ 14.592 |  |
| MATCH | Diamond Rd & SW 13th St & SW 9th Ave | G079 | 6.2 | traffic signal | 26010000 @ 13.623 |  |
| MATCH | East University Ave & 1st St | G109 | 30.6 | traffic signal | 26070000 @ 20.426 |  |
| MATCH | East University Ave & 3rd St | G110 | 29.8 | traffic signal | 26070000 @ 20.519 |  |
| MATCH | East University Ave & 7th St | G113 | 28.6 | traffic signal | 26070000 @ 20.801 |  |
| MATCH | East University Ave & 9th St | G116 | 34.4 | traffic signal | 26070000 @ 20.983 |  |
| MATCH | East University Ave & North Main St & South Main St & West University Ave | G102 | 13.9 | traffic signal | 26020000 @ 2.404 |  |
| MATCH | East University Ave & North Main St & South Main St & West University Ave | G102 | 29.0 | traffic signal | 26070000 @ 20.362 |  |
| MATCH | East University Ave & SE 11th St & Waldo Rd | G120 | 5.6 | traffic signal | 26070000 @ 21.167 |  |
| MATCH | East University Ave & SE 11th St & Waldo Rd | G120 | 5.6 | traffic signal | 26080000 @ 0.0 |  |
| MATCH | Hull Rd & SW 34th St | G039 | 14.0 | traffic signal | 26250000 @ 2.335 |  |
| MATCH | Inner Rd & SW 13th St | G078 | 1.7 | traffic signal | 26010000 @ 13.879 |  |
| MATCH | Museum Rd & SW 13th St & SW 8th Ave | G072 | 12.5 | traffic signal | 26010000 @ 13.707 |  |
| MATCH | NE 12th Ave & Waldo Rd | G122 | 12.0 | traffic signal | 26050000 @ 4.298 |  |
| MATCH | NE 16th Ave & Waldo Rd | G123 | 12.0 | traffic signal | 26050000 @ 4.542 |  |
| MATCH | NE 8th Ave & Waldo Rd | G121 | 28.2 | traffic signal | 26050000 @ 3.964 |  |
| MATCH | NW 10th Ave & NW 13th St | G083 | 1.0 | traffic signal | 26010000 @ 14.835 |  |
| MATCH | NW 10th Ave & NW 6th St | G089 | 28.4 | traffic signal | 26020000 @ 3.367 |  |
| MATCH | NW 13th St & NW 16th Ave & NW 16th Blvd | G084 | 2.1 | traffic signal | 26010000 @ 15.212 |  |
| MATCH | NW 13th St & NW 3rd Ave | G080 | 1.7 | traffic signal | 26010000 @ 14.332 |  |
| MATCH | NW 13th St & NW 5th Ave | G081 | 0.9 | traffic signal | 26010000 @ 14.457 |  |
| MATCH | NW 13th St & NW 7th Ave | G082 | 0.9 | traffic signal | 26010000 @ 14.583 |  |
| MATCH | NW 16th Ave & NW 16th Blvd & NW 34th St | G044 | 13.2 | traffic signal | 26250000 @ 4.345 |  |
| MATCH | NW 16th Ave & NW 6th St | G091 | 32.2 | traffic signal | 26020000 @ 3.742 |  |
| MATCH | NW 34th St & NW 8th Ave | G042 | 8.1 | traffic signal | 26250000 @ 3.847 |  |
| MATCH | NW 55th St & West Newberry Rd | G011 | 26.6 | traffic signal | 26070000 @ 15.652 |  |
| MATCH | NW 57th St & West Newberry Rd | G010 | 24.7 | traffic signal | 26070000 @ 15.525 |  |
| MATCH | NW 60th St & West Newberry Rd | G009 | 25.4 | traffic signal | 26070000 @ 15.351 |  |
| MATCH | NW 62nd St & West Newberry Rd | G007 | 23.7 | traffic signal | 26070000 @ 15.207 |  |
| MATCH | NW 66th St & West Newberry Rd | G006 | 15.8 | traffic signal | 26070000 @ 14.999 |  |
| MATCH | NW 69th Ter & West Newberry Rd | G004 | 24.0 | traffic signal | 26070000 @ 14.756 |  |
| MATCH | NW 6th St & NW 8th Ave | G090 | 22.1 | traffic signal | 26020000 @ 3.253 |  |
| MATCH | Newberry Rd & NW 38th St & West University Ave | G029 | 34.0 | traffic signal | 26070000 @ 16.987 |  |
| MATCH | Newberry Rd & NW 39th Rd | G027 | 41.2 | traffic signal | 26070000 @ 16.83 |  |
| MATCH | Newberry Rd & NW 43rd St & NW 44th St | G017 | 28.2 | traffic signal | 26070000 @ 16.372 |  |
| MATCH | Newberry Rd & NW 48th Blvd | G016 | 20.0 | traffic signal | 26070000 @ 16.1 |  |
| MATCH | Newberry Rd & NW 53rd Ter & NW 8th Ave & West Newberry Rd | G013 | 21.8 | traffic signal | 26070000 @ 15.747 |  |
| MATCH | North Main St & 1st Ave | G103 | 24.6 | traffic signal | 26020000 @ 2.448 |  |
| MATCH | North Main St & 2nd Ave | G100 | 25.3 | traffic signal | 26020000 @ 2.492 |  |
| MATCH | North Main St & 8th Ave | G106 | 35.3 | traffic signal | 26020000 @ 2.89 |  |
| MATCH | Oaks Mall & West Newberry Rd | G005 | 23.0 | traffic signal | 26070000 @ 14.917 |  |
| MATCH | Radio Rd & SW 34th St | G040 | 11.8 | traffic signal | 26250000 @ 2.652 |  |
| MATCH | SE 11th St & SE 2nd Ave | G119 | 8.8 | traffic signal | 26050000 @ 3.25 |  |
| MATCH | SE 11th St & SE 4th Ave | G118 | 7.0 | traffic signal | 26050000 @ 3.123 |  |
| MATCH | SE 11th St & SE 7th Ave | G117 | 6.6 | traffic signal | 26050000 @ 2.953 |  |
| MATCH | SE 16th Ave & SE Williston Rd | G111 | 9.2 | traffic signal | 26050000 @ 1.583 |  |
| MATCH | SW 13th St & SW 14th Dr | G073 | 9.5 | traffic signal | 26010000 @ 12.284 |  |
| MATCH | SW 13th St & SW 16th Ave | G074 | 3.5 | traffic signal | 26004000 @ 0.924 |  |
| MATCH | SW 13th St & SW 16th Ave | G074 | 9.1 | traffic signal | 26010000 @ 13.125 |  |
| MATCH | SW 13th St & SW 2nd Ave & Union Rd | G077 | 5.1 | traffic signal | 26010000 @ 14.077 |  |
| MATCH | SW 13th St & SW 4th Ave | G076 | 6.6 | traffic signal | 26010000 @ 13.96 |  |
| MATCH | SW 13th St & SW Williston Rd | G071 | 6.7 | traffic signal | 26050000 @ 0.0 |  |
| MATCH | SW 13th St & SW Williston Rd | G071 | 6.7 | traffic signal | 26220000 @ 11.101 |  |
| MATCH | SW 13th St & SW Williston Rd | G071 | 10.5 | traffic signal | 26010000 @ 11.628 |  |
| MATCH | SW 16th Ave & SW 16th St | G069 | 7.7 | traffic signal | 26004000 @ 0.686 |  |
| MATCH | SW 16th Ave & SW 6th St | G094 | 8.2 | traffic signal | 26004000 @ 1.494 |  |
| MATCH | SW 20th Ave & SW 34th St | G037 | 12.0 | traffic signal | 26250000 @ 2.101 |  |
| MATCH | SW 23rd St & SW Williston Rd | G053 | 17.9 | traffic signal | 26220000 @ 10.228 |  |
| MATCH | SW 25th Ter & SW Williston Rd | G051 | 8.5 | traffic signal | 26220000 @ 9.977 |  |
| MATCH | SW 2nd Ave & SW 34th St | G043 | 17.3 | traffic signal | 26250000 @ 3.212 |  |
| MATCH | SW 2nd Ave & Village Dr | G050 | 4.4 | traffic signal | 26070068 @ 1.173 |  |
| MATCH | SW 2nd Ave & West University Ave | G032 | 48.3 | traffic signal | 26070068 @ 0.0 |  |
| MATCH | SW 2nd Ave & West University Ave | G032 | 25.1 | traffic signal | 26070000 @ 17.07 |  |
| MATCH | SW 34th St & SW 35th Pl | G035 | 11.0 | traffic signal | 26250000 @ 1.238 |  |
| MATCH | SW 34th St & SW 39th Blvd | G041 | 9.2 | traffic signal | 26250000 @ 0.979 |  |
| MATCH | SW 34th St & SW 42nd Ave & SW 42nd Pl | G046 | 14.4 | traffic signal | 26250000 @ 0.712 |  |
| MATCH | SW 34th St & SW 47th Ave | G047 | 8.0 | traffic signal | 26250000 @ 0.368 |  |
| MATCH | SW 34th St & SW Archer Rd | G038 | 12.2 | traffic signal | 26250000 @ 1.608 |  |
| MATCH | SW 34th St & SW Archer Rd | G038 | 7.9 | traffic signal | 26090000 @ 13.649 |  |
| MATCH | SW 34th St & SW Williston Rd | G048 | 20.4 | traffic signal | 26220000 @ 9.046 |  |
| MATCH | SW 34th St & SW Williston Rd | G048 | 9.5 | traffic signal | 26250000 @ 0.0 |  |
| MATCH | SW 34th St & Windmeadows Blvd | G036 | 13.8 | traffic signal | 26250000 @ 1.697 |  |
| MATCH | SW 35 Blvd & SW Archer Rd | G034 | 13.8 | traffic signal | 26090000 @ 13.321 |  |
| MATCH | SW 37th Blvd & SW 39th Blvd & SW Archer Rd | G031 | 14.4 | traffic signal | 26090000 @ 13.0 |  |
| MATCH | SW 40th Blvd & SW Archer Rd | G026 | 12.2 | traffic signal | 26090000 @ 12.764 |  |
| MATCH | SW Archer Rd | G024 | 10.1 | traffic signal | 26090000 @ 12.642 |  |
| MATCH | SW Williston Rd | G045 | 34.8 | traffic signal | 26220000 @ 8.931 |  |
| MATCH | Shealy Dr & SW 16th Ave | G057 | 8.1 | traffic signal | 26004000 @ 0.181 |  |
| MATCH | South Main St & 16th Ave | G096 | 5.0 | traffic signal | 26020000 @ 1.256 |  |
| MATCH | South Main St & 16th Ave | G096 | 13.4 | traffic signal | 26004000 @ 1.651 |  |
| MATCH | South Main St & 1st Ave | G101 | 25.1 | traffic signal | 26020000 @ 2.335 |  |
| MATCH | South Main St & 2nd Ave & Second Ave | G104 | 16.9 | traffic signal | 26020000 @ 2.287 |  |
| MATCH | South Main St & 4th Ave | G105 | 25.8 | traffic signal | 26020000 @ 2.15 |  |
| MATCH | University Ave @ 13th St | U8 | 4.2 | traffic signal | 26010000 @ 14.203 |  |
| MATCH | University Ave @ 13th St | U8 | 29.2 | traffic signal | 26070000 @ 19.5 |  |
| MATCH | University Ave @ 34th St | U1 | 15.2 | traffic signal | 26250000 @ 3.332 |  |
| MATCH | University Ave @ 34th St | U1 | 24.4 | traffic signal | 26070000 @ 17.505 |  |
| MATCH | University Ave @ Buckman Dr / NW 17th St | U6 | 36.4 | traffic signal | 26070000 @ 19.179 |  |
| MATCH | University Ave @ Fletcher Dr / NW 18th St | U5 | 27.0 | traffic signal | 26070000 @ 19.081 |  |
| MATCH | University Ave @ Gale Lemerand Dr / NW 20th Ter | U4 | 38.0 | traffic signal | 26070000 @ 18.875 |  |
| MATCH | University Ave @ NW 15th St | U7 | 28.6 | traffic signal | 26070000 @ 19.352 |  |
| MATCH | University Ave @ NW 21st Ter / SW 2nd Ave | U3 | 24.1 | traffic signal | 26070000 @ 18.724 |  |
| MATCH | University Ave @ NW 22nd St | U2 | 39.5 | traffic signal | 26070000 @ 18.636 |  |
| MATCH | West Newberry Rd | G003 | 42.0 | traffic signal | 26070000 @ 14.665 |  |
