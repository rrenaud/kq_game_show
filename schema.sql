-- picks.round holds the clip id (HiveMind game id), not the play position,
-- so reordering rounds keeps answers within a season.
CREATE TABLE IF NOT EXISTS players(id TEXT PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS picks(
 season TEXT, player TEXT REFERENCES players(id), round INTEGER, side TEXT, points INTEGER,
 PRIMARY KEY(season,player,round));
