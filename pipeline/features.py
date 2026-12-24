"""Turn plays and box scores into one row per player, season and metric.

Every metric is (value, sample). Points-added metrics are adjusted for the opponent on each play.
"""
import polars as pl

from .sources import college

PLAY_COLS = [
    "game_id", "play_id", "week", "pass", "rush", "sack", "completion", "pass_attempt", "int", "EPA", "EPA_success",
    "cpoe", "yds_receiving", "yds_rushed", "line_yards", "open_field_yards", "standard_down", "pass_td",
    "first_down_created", "air_yards", "yards_after_catch", "start.pos_team.id", "start.def_pos_team.id",
    "passer_player_id", "rusher_player_id", "receiver_player_id", "solo_tackle_1_player_id",
    "tackle_for_loss_1_player_id", "fumble_player_id", "statYardage", "kneel_down",
]
b = lambda c: pl.col(c).cast(pl.Float64)


def _num(df, names):
    return df.with_columns([pl.col(n).cast(pl.Float64, strict=False) if n in df.columns
                            else pl.lit(None, pl.Float64).alias(n) for n in names])


def load_plays(season, current):
    p = pl.scan_parquet(college("pbp", season, current)).select(PLAY_COLS).collect()
    p = p.rename({"start.pos_team.id": "off", "start.def_pos_team.id": "def"})
    p = p.filter((pl.col("pass") | pl.col("rush")) & ~pl.col("kneel_down").fill_null(False)
                 & pl.col("EPA").is_not_null() & pl.col("off").is_not_null())
    # What each defense usually allows, against the average defense, pulled toward zero for thin samples.
    d = p.group_by("def", "pass").agg(allowed=pl.col("EPA").mean(), n=pl.len())
    d = d.with_columns(adj=(pl.col("allowed") - p["EPA"].mean()) * pl.col("n") / (pl.col("n") + 100)).with_columns(
        adj=pl.col("adj") - (pl.col("adj") * pl.col("n")).sum().over("pass") / pl.col("n").sum().over("pass"))
    return p.join(d.select("def", "pass", "adj"), on=["def", "pass"], how="left").with_columns(epa=pl.col("EPA") - pl.col("adj"))


def long(df, key, **metrics):
    """Reshape to athlete, metric, value, n. metrics maps a name to (value column, sample column)."""
    return pl.concat([
        df.select(pl.col(key).cast(pl.Int64).alias("athlete"), pl.lit(m).alias("metric"),
                  b(v).alias("value"), b(n).alias("n"))
        for m, (v, n) in metrics.items()
    ]).drop_nulls()


def season_features(season, current):
    p = load_plays(season, current)
    ratings = pl.read_parquet(college("ratings", season, current)).select("team_id", "adj_def_epa", "net_z")
    top40 = ratings.sort("adj_def_epa").head(40)["team_id"].to_list()  # fewer points allowed is better
    out = []
    passes, runs = p.filter("pass"), p.filter("rush")

    # Passers
    q = passes.filter(pl.col("passer_player_id").is_not_null()).with_columns(att=~pl.col("sack"))
    g = q.group_by("passer_player_id").agg(
        db=pl.len(), att=pl.col("att").sum(), epa=pl.col("epa").mean(), cpoe=pl.col("cpoe").mean(),
        cpoe_n=pl.col("cpoe").count(), sacks=b("sack").mean(),
        deep=(pl.col("completion") & (pl.col("yds_receiving") >= 20)).sum() / pl.col("att").sum(),
        ints=b("int").sum() / pl.col("att").sum(),
        std=pl.col("epa").filter(pl.col("standard_down")).mean(), std_n=pl.col("standard_down").sum(),
    ).filter(pl.col("att") > 0)
    out.append(long(g, "passer_player_id", epa_db=("epa", "db"), cpoe=("cpoe", "cpoe_n"), sack_rate=("sacks", "db"),
                    deep_rate=("deep", "att"), int_rate=("ints", "att"), std_epa=("std", "std_n"), career_db=("db", "db")))

    # Runners. The passer list decides who gets a quarterback rushing value.
    team_runs = runs.group_by("off", "game_id").agg(team_c=pl.len())
    r = runs.filter(pl.col("rusher_player_id").is_not_null()).with_columns(
        after=pl.col("yds_rushed") - pl.col("line_yards"),
        fum=(pl.col("fumble_player_id") == pl.col("rusher_player_id")).fill_null(False))
    per_game = r.group_by("rusher_player_id", "off", "game_id").agg(c=pl.len()).join(team_runs, on=["off", "game_id"])
    share = per_game.group_by("rusher_player_id").agg(share=pl.col("c").sum() / pl.col("team_c").sum(), games=pl.len())
    g = r.group_by("rusher_player_id").agg(
        c=pl.len(), epa=pl.col("epa").mean(), epa_sum=pl.col("epa").sum(), success=b("EPA_success").mean(),
        explosive=b(("yds_rushed")).ge(10).mean(), after=pl.col("after").mean(),
        open=pl.col("open_field_yards").fill_null(0).mean(), yds=pl.col("yds_rushed").sum(),
    ).join(share, on="rusher_player_id")
    out.append(long(g, "rusher_player_id", epa_rush=("epa", "c"), success=("success", "c"), explosive=("explosive", "c"),
                    after_line=("after", "c"), open_yards=("open", "c"), workload=("share", "c")))
    qg = q.group_by("passer_player_id").agg(qgames=pl.col("game_id").n_unique())
    g = g.join(qg, left_on="rusher_player_id", right_on="passer_player_id").with_columns(rv=pl.col("epa_sum") / pl.col("qgames"))
    out.append(long(g, "rusher_player_id", rush_value=("rv", "qgames")))

    # Receivers
    team_pass = passes.group_by("off", "game_id").agg(
        t_att=(~pl.col("sack")).sum(), t_yds=pl.col("yds_receiving").filter(pl.col("completion")).sum(),
        t_td=pl.col("pass_td").sum())
    t = passes.filter(pl.col("receiver_player_id").is_not_null())
    pg = t.group_by("receiver_player_id", "off", "def", "game_id").agg(
        yds=pl.col("yds_receiving").filter(pl.col("completion")).sum(), td=pl.col("pass_td").sum(),
        rec=pl.col("completion").sum()).join(team_pass, on=["off", "game_id"])
    g = pg.group_by("receiver_player_id").agg(
        pl.col("yds", "td", "rec", "t_att", "t_yds", "t_td").sum(), games=pl.len(),
        top_yds=pl.col("yds").filter(pl.col("def").is_in(top40)).mean(), top_n=pl.col("def").is_in(top40).sum())
    c = t.filter("completion").group_by("receiver_player_id").agg(
        fd=(pl.col("first_down_created").fill_null(False) | pl.col("pass_td")).mean(),
        big=(pl.col("yds_receiving") >= 20).mean(), yac=pl.col("yards_after_catch").mean(), yac_n=pl.col("yards_after_catch").count())
    bl = t.group_by("receiver_player_id").agg(behind=(pl.col("air_yards") <= 0).mean(), behind_n=pl.col("air_yards").count())
    g = g.join(c, on="receiver_player_id", how="left").join(bl, on="receiver_player_id", how="left").filter(pl.col("rec") > 0)
    g = g.with_columns(rypta=pl.col("yds") / pl.col("t_att"), ypr=pl.col("yds") / pl.col("rec"),
                       yshare=pl.col("yds") / pl.col("t_yds").clip(1),
                       share=0.5 * pl.col("yds") / pl.col("t_yds").clip(1) + 0.5 * pl.col("td") / pl.col("t_td").clip(1))
    m = dict(rypta=("rypta", "t_att"), team_share=("share", "t_att"), top40=("top_yds", "top_n"), fd_td=("fd", "rec"),
             ypr=("ypr", "rec"), big_catch=("big", "rec"), yards_share=("yshare", "t_att"))
    if season == current:  # charted for every catch only from 2026
        m |= dict(yac=("yac", "yac_n"), behind_line=("behind", "behind_n"))
    out.append(long(g, "receiver_player_id", **m))

    out += defense(season, current, p, passes)
    out.append(run_share(season, current, p))

    # Penalties
    part = pl.read_parquet(college("participants", season, current), columns=["game_id", "play_id", "penalized_player_id"])
    pen = part.drop_nulls().group_by(pl.col("penalized_player_id").cast(pl.Int64).alias("athlete")).agg(pen=pl.len())

    feats = pl.concat(out).with_columns(season=pl.lit(season))
    sched = schedule(p, ratings, season)
    return feats, team_line(p, season), pen.with_columns(season=pl.lit(season)), sched


def defense(season, current, p, passes):
    """Sacks from play participants; other counts from box scores where nearly every game has one."""
    part = pl.read_parquet(college("participants", season, current),
                           columns=["game_id", "sacked_by_player_ids", "pass_defender_player_ids"])
    ids = lambda col: part.select("game_id", ids=pl.col(col).str.extract_all(r"\d+")).filter(pl.col("ids").list.len() > 0)
    sk = ids("sacked_by_player_ids").with_columns(share=1 / pl.col("ids").list.len()).explode("ids").group_by(
        pl.col("ids").cast(pl.Int64).alias("athlete"), "game_id").agg(sacks=pl.col("share").sum())

    box = pl.read_parquet(college("box", season, current))
    d = _num(box.filter(pl.col("category") == "defensive"),
             ["soloTackles", "totalTackles", "tacklesForLoss", "passesDefended", "hurries"])
    full_box = d["game_id"].n_unique() > 0.8 * p["game_id"].n_unique()
    ints = _num(box.filter(pl.col("category") == "interceptions"), ["interceptions"]).group_by(
        pl.col("athlete_id").alias("athlete"), "game_id").agg(ints=pl.col("interceptions").sum())

    solo = p.filter(pl.col("solo_tackle_1_player_id").is_not_null()).with_columns(
        athlete=pl.col("solo_tackle_1_player_id"),
        near=pl.coalesce(pl.when("rush").then("yds_rushed").otherwise("yds_receiving"), "statYardage") <= 2)
    st = solo.group_by("athlete", "game_id", "def").agg(solo=pl.len(), stops=(pl.col("near") | pl.col("sack")).sum())
    tfl = p.filter(pl.col("tackle_for_loss_1_player_id").is_not_null()).group_by(
        pl.col("tackle_for_loss_1_player_id").alias("athlete"), "game_id").agg(tfl=pl.len().cast(pl.Float64))
    pd_ = ids("pass_defender_player_ids").explode("ids").group_by(
        pl.col("ids").cast(pl.Int64).alias("athlete"), "game_id").agg(pd=pl.len().cast(pl.Float64))
    if full_box:
        key = [pl.col("athlete_id").alias("athlete"), "game_id"]
        tfl = d.select(*key, tfl=pl.col("tacklesForLoss"))
        pd_ = d.select(*key, pd=pl.col("passesDefended"))
        st = d.select(*key, pl.col("team_id").alias("def"), solo=pl.col("soloTackles")).join(
            st.select("athlete", "game_id", "stops"), on=["athlete", "game_id"], how="left")
    g = st.join(sk, on=["athlete", "game_id"], how="full", coalesce=True)
    for other in (tfl, pd_, ints):
        g = g.join(other, on=["athlete", "game_id"], how="full", coalesce=True)
    if full_box:
        g = g.join(d.select(pl.col("athlete_id").alias("athlete"), "game_id", hurries="hurries"), on=["athlete", "game_id"], how="left")
    else:
        g = g.with_columns(hurries=pl.lit(None, pl.Float64))
    g = g.sort("athlete", "game_id", "def", "solo", "tfl").unique(["athlete", "game_id"], keep="last", maintain_order=True)
    home = g.drop_nulls("def").group_by("athlete").agg(team=pl.col("def").mode().min())
    g = g.join(home, on="athlete").with_columns(pl.col("solo", "stops", "sacks", "tfl", "pd", "ints").fill_null(0))
    totals = g.group_by("team", "game_id").agg(t_solo=pl.col("solo").sum(), t_tfl=pl.col("tfl").sum())
    opp = passes.group_by(pl.col("def").alias("team"), "game_id").agg(
        opp_db=pl.len(), opp_epa=(pl.col("EPA")).sum())
    g = g.join(totals, on=["team", "game_id"]).join(opp, on=["team", "game_id"], how="left")
    s = g.group_by("athlete").agg(
        pl.col("solo", "stops", "sacks", "tfl", "pd", "ints", "t_solo", "t_tfl", "opp_db", "opp_epa").sum(),
        hur=pl.col("hurries").fill_null(0).sum(), games=pl.len()).filter(pl.col("opp_db") > 0)
    s = s.with_columns(
        stops=pl.col("stops") / pl.col("games"), solo_share=pl.col("solo") / pl.col("t_solo").clip(1),
        tfl_share=pl.col("tfl") / pl.col("t_tfl").clip(1), sack_share=pl.col("sacks") / pl.col("opp_db"),
        pressure=(pl.col("sacks") + pl.col("hur")) / pl.col("opp_db"), blitz=(pl.col("sacks") + pl.col("hur")) / pl.col("games"),
        pd_pg=pl.col("pd") / pl.col("games"), ball_pg=(2 * pl.col("ints") + pl.col("pd")) / pl.col("games"),
        opp_pass_epa=pl.col("opp_epa") / pl.col("opp_db"))
    m = {k: (k, "games") for k in ("stops", "solo_share", "tfl_share", "sack_share", "opp_pass_epa")}
    # Hurries and passes defended are recorded unevenly in some years; those years are left out, not guessed.
    if full_box:
        m |= {k: (k, "games") for k in ("pressure", "blitz")}
    if full_box or season <= 2020:
        m |= {k: (k, "games") for k in ("pd_pg", "ball_pg")}
    return [long(s, "athlete", **m), long(s, "athlete", def_games=("games", "games"))]


def run_share(season, current, p):
    """Share of a defender's tackles, solo or assisted, made on runs instead of completed passes. Safeties sit well above corners."""
    part = pl.read_parquet(college("participants", season, current), columns=["game_id", "play_id", "tackler_player_ids", "assisted_by_player_ids"])
    t = part.select("game_id", "play_id", athlete=pl.concat_str(
        [pl.col("tackler_player_ids").fill_null(""), pl.col("assisted_by_player_ids").fill_null("")], separator=" ").str.extract_all(r"\d+")
    ).explode("athlete").drop_nulls().with_columns(pl.col("athlete").cast(pl.Int64))
    t = t.join(p.filter(pl.col("rush") | pl.col("completion")).select("game_id", "play_id", "rush"), on=["game_id", "play_id"])
    g = t.group_by("athlete").agg(share=b("rush").mean(), tackles=pl.len())
    return long(g, "athlete", run_share=("share", "tackles"))


def team_line(p, season):
    """Whole-line results. Free data cannot credit an individual blocker."""
    a = p.filter("pass").group_by("off").agg(team_sack_rate=b("sack").mean())
    r = p.filter("rush").group_by("off").agg(team_line_yards=b("line_yards").mean())
    return a.join(r, on="off").rename({"off": "team"}).with_columns(season=pl.lit(season))


def schedule(p, ratings, season):
    """Average opponent strength for each team, in standard deviations."""
    opp = p.select(pl.col("off").alias("team"), "game_id", opp="def").unique()
    s = opp.join(ratings.select(pl.col("team_id").alias("opp"), "net_z"), on="opp", how="left").with_columns(
        pl.col("net_z").fill_null(-2.0)).group_by("team").agg(sos=pl.col("net_z").mean())
    own = ratings.select(pl.col("team_id").alias("team"), own="net_z")
    fbs = s.join(own, on="team")
    return fbs.with_columns(sos=(pl.col("sos") - fbs["sos"].mean()) / fbs["sos"].std(), season=pl.lit(season))
