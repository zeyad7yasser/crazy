import { useEffect, useMemo, useState } from "react";
import {
  createRoom,
  devLogin,
  getChessMatch,
  getBilliardsMatch,
  getExtraGame,
  getWerewolfMatch,
  joinRoom,
  listRooms,
  listFriends,
  listNotifications,
  makeChessMove,
  strikeBilliards,
  actExtraGame,
  readyRoom,
  startRoom,
  telegramLogin,
  wsUrl,
  type ChessMatch,
  type BilliardsMatch,
  type ExtraGameMatch,
  type WerewolfMatch,
} from "./api";
import type { Room, User } from "./types";

declare global {
  interface Window {
    Telegram?: {
      WebApp?: {
        initData: string;
        ready: () => void;
        expand: () => void;
        colorScheme?: "light" | "dark";
      };
    };
  }
}

const games = [
  { id: "chess", icon: "♟", name: "الشطرنج", caption: "تحديات واستراتيجيات" },
  { id: "werewolf", icon: "🐺", name: "الذئب", caption: "لعب اجتماعي جماعي" },
  { id: "billiards", icon: "🎱", name: "البلياردو", caption: "لعبة فيزيائية ثنائية الأبعاد" },
  { id: "uno", icon: "🃏", name: "UNO", caption: "أسرع في خلط الورق" },
  { id: "ludo", icon: "🎲", name: "Ludo", caption: "سباق القطع" },
  { id: "domino", icon: "▦", name: "Domino", caption: "سلسلة القطع" },
  { id: "connect4", icon: "🔴", name: "أربع متتالية", caption: "اصطفاف الألوان" },
  { id: "xo", icon: "❌", name: "XO", caption: "المعارك السريعة" },
  { id: "checkers", icon: "⚫", name: "الدامة", caption: "حركة القطع" },
  { id: "backgammon", icon: "🎲", name: "الطاولة", caption: "النرد والقطع" },
  { id: "memory", icon: "🧠", name: "الذاكرة", caption: "طابق البطاقات" },
  { id: "racing", icon: "🏎️", name: "سباق", caption: "تحدي السرعة" },
  { id: "trivia", icon: "❓", name: "أسئلة", caption: "اختبار المعرفة" },
];

const roleNames: Record<string, string> = {
  wolf: "الذئب",
  villager: "القروي",
  doctor: "الطبيب",
  seer: "العراف",
  guard: "الحارس",
  witch: "الساحرة",
  hunter: "الصياد",
};

const chessPieceImages: Record<string, string> = {
  p: "/assets/chess/black-pawn.svg",
  r: "/assets/chess/black-rook.svg",
  n: "/assets/chess/black-knight.svg",
  b: "/assets/chess/black-bishop.svg",
  q: "/assets/chess/black-queen.svg",
  k: "/assets/chess/black-king.svg",
  P: "/assets/chess/white-pawn.svg",
  R: "/assets/chess/white-rook.svg",
  N: "/assets/chess/white-knight.svg",
  B: "/assets/chess/white-bishop.svg",
  Q: "/assets/chess/white-queen.svg",
  K: "/assets/chess/white-king.svg",
};

function fenToBoard(fen: string): (string | null)[][] {
  const ranks = fen.split(" ")[0].split("/");
  return ranks.map((rank) => {
    const row: (string | null)[] = [];
    for (const char of rank) {
      if (/^\d$/.test(char)) {
        for (let index = 0; index < Number(char); index += 1) row.push(null);
      } else {
        row.push(char);
      }
    }
    return row;
  });
}

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState("");
  const [rooms, setRooms] = useState<Room[]>([]);
  const [activeRoom, setActiveRoom] = useState<Room | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState("home");
  const [chessMatch, setChessMatch] = useState<ChessMatch | null>(null);
  const [billiardsMatch, setBilliardsMatch] = useState<BilliardsMatch | null>(null);
  const [extraMatch, setExtraMatch] = useState<ExtraGameMatch | null>(null);
  const [werewolfMatch, setWerewolfMatch] = useState<WerewolfMatch | null>(null);
  const [friends, setFriends] = useState<User[]>([]);
  const [notifications, setNotifications] = useState<{title:string; body:string}[]>([]);
  const [selectedSquare, setSelectedSquare] = useState("");

  useEffect(() => {
    const telegram = window.Telegram?.WebApp;
    telegram?.ready();
    telegram?.expand();
    const authenticate = async () => {
      try {
        const result = telegram?.initData
          ? await telegramLogin(telegram.initData)
          : await devLogin();
        setToken(result.access_token);
        setUser(result.user);
      } catch (reason) {
        setError(reason instanceof Error ? reason.message : "تعذر تسجيل الدخول");
      } finally {
        setLoading(false);
      }
    };
    void authenticate();
  }, []);

  useEffect(() => {
    if (!token) return;
    void listRooms(token).then(setRooms).catch((reason) => setError(String(reason)));
    void listFriends(token).then(setFriends).catch(() => setFriends([]));
    void listNotifications(token).then(setNotifications).catch(() => setNotifications([]));
  }, [token]);

  useEffect(() => {
    if (!activeRoom || !token) return;
    const socket = new WebSocket(wsUrl(activeRoom.code, token));
    socket.onmessage = (event) => {
      const message = JSON.parse(event.data);
      if (message.type === "room_update" && message.room) setActiveRoom(message.room);
    };
    socket.onclose = () => setError("تم قطع الاتصال بالغرفة");
    return () => socket.close();
  }, [activeRoom?.code, token]);

  useEffect(() => {
    if (!token) return;
    const params = new URLSearchParams(window.location.search);
    const code = params.get("room");
    const game = params.get("game");
    if (code) {
      void joinRoom(token, code.toUpperCase()).then(setActiveRoom).catch((reason) => setError(String(reason)));
    } else if (game) {
      const name = game === "chess" ? "غرفة الشطرنج" : "غرفة الذئب";
      void createRoom(token, game, name).then((room) => {
        setActiveRoom(room);
        setTab("room");
      }).catch((reason) => setError(String(reason)));
    }
  }, [token]);

  useEffect(() => {
    if (!token || activeRoom?.game_type !== "chess" || activeRoom.status !== "playing") return;
    void getChessMatch(token, activeRoom.code)
      .then(setChessMatch)
      .catch((reason) => setError(String(reason)));
  }, [token, activeRoom?.code, activeRoom?.game_type, activeRoom?.status]);

  useEffect(() => {
    if (!token || activeRoom?.game_type !== "billiards" || activeRoom.status !== "playing") return;
    void getBilliardsMatch(token, activeRoom.code)
      .then(setBilliardsMatch)
      .catch((reason) => setError(String(reason)));
  }, [token, activeRoom?.code, activeRoom?.game_type, activeRoom?.status]);

  useEffect(() => {
    if (!token || activeRoom?.game_type !== "werewolf" || activeRoom.status !== "playing") return;
    void getWerewolfMatch(token, activeRoom.code)
      .then(setWerewolfMatch)
      .catch((reason) => setError(String(reason)));
  }, [token, activeRoom?.code, activeRoom?.game_type, activeRoom?.status]);

  useEffect(() => {
    if (!token || !activeRoom || activeRoom.status !== "playing") return;
    if (!["uno","ludo","domino","connect4","xo","checkers","backgammon","cards","memory","racing","trivia"].includes(activeRoom.game_type)) return;
    void getExtraGame(token, activeRoom.code)
      .then(setExtraMatch)
      .catch((reason) => setError(String(reason)));
  }, [token, activeRoom?.code, activeRoom?.game_type, activeRoom?.status]);

  const openRoom = async (game: (typeof games)[number]) => {
    if (!token) return;
    try {
      setError("");
      const room = await createRoom(token, game.id, `غرفة ${game.name}`);
      setActiveRoom(room);
      setRooms((current) => [room, ...current]);
      setTab("room");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "تعذر إنشاء الغرفة");
    }
  };

  const join = async (room: Room) => {
    if (!token) return;
    try {
      setError("");
      setActiveRoom(await joinRoom(token, room.code));
      setTab("room");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "تعذر الانضمام");
    }
  };

  const memberCount = useMemo(
    () => activeRoom?.members.length ?? 0,
    [activeRoom],
  );

  if (loading) return <main className="screen"><div className="loader" /><p>جارٍ التحميل...</p></main>;

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="avatar">{user?.first_name?.charAt(0) || "?"}</div>
        <div className="identity">
          <strong>{user?.first_name || "لاعب"}</strong>
          <span>المستوى {user?.level || 1}</span>
        </div>
        <button className="coins" type="button" aria-label="الرصيد">◈ {user?.coins || 0}</button>
      </header>

      {error && <div className="error" role="alert">{error}</div>}

      {tab === "home" && (
        <section className="content">
          <div className="hero">
            <span className="eyebrow">مغامرتك تبدأ الآن</span>
            <h1>اختر لعبة وابدأ اللعب</h1>
            <p>انسجم مع أصدقائك في غرف لحظية وآمنة.</p>
          </div>
          <div className="section-title"><h2>الألعاب</h2><button type="button" onClick={() => setTab("games")}>عرض الكل</button></div>
          <div className="game-grid">
            {games.map((game) => (
              <article className="game-card" key={game.id}>
                <div className="game-icon">{game.icon}</div>
                <h3>{game.name}</h3>
                <p>{game.caption}</p>
                <button type="button" onClick={() => openRoom(game)}>إنشاء غرفة</button>
              </article>
            ))}
          </div>
          <div className="section-title"><h2>الغرف العامة</h2></div>
          <div className="room-list">
            {rooms.length === 0 && <p className="empty">لا توجد غرف الآن. أنشئ غرفتك الأولى.</p>}
            {rooms.map((room) => (
              <button className="room-row" type="button" key={room.code} onClick={() => join(room)}>
                <span className="room-icon">{room.game_type === "chess" ? "♟" : "🐺"}</span>
                <span><strong>{room.name}</strong><small>{room.members.length}/{room.max_players} لاعبين</small></span>
                <b>انضمام</b>
              </button>
            ))}
          </div>
        </section>
      )}

      {tab === "games" && (
        <section className="content">
          <h1>مكتبة الألعاب</h1>
          <div className="game-grid">{games.map((game) => (
            <article className="game-card" key={game.id}>
              <div className="game-icon">{game.icon}</div><h3>{game.name}</h3><p>{game.caption}</p>
              <button type="button" onClick={() => openRoom(game)}>إنشاء غرفة</button>
            </article>
          ))}</div>
        </section>
      )}

      {tab === "room" && activeRoom && (
        <section className="content">
          <button className="back" type="button" onClick={() => setTab("home")}>← العودة</button>
          <div className="room-head">
            <div><span>الغرفة</span><h1>{activeRoom.name}</h1></div>
            <code>{activeRoom.code}</code>
          </div>
          <div className="status">الحالة: {activeRoom.status === "waiting" ? "في انتظار اللاعبين" : "المباراة بدأت"}</div>
          {activeRoom.game_type === "chess" && activeRoom.status === "playing" && chessMatch && (
            <div className="chess-panel">
              <div className="chess-meta">
                <span>{chessMatch.checkmate ? "كش مات" : chessMatch.check ? "كش" : `الدور: ${chessMatch.turn}`}</span>
                <small>{chessMatch.status}</small>
              </div>
              <div className="chess-board" dir="ltr">
                {fenToBoard(chessMatch.fen).flatMap((row, rowIndex) =>
                  row.map((piece, columnIndex) => {
                    const square = `${String.fromCharCode(97 + columnIndex)}${8 - rowIndex}`;
                    return (
                      <button
                        type="button"
                        className={`${(rowIndex + columnIndex) % 2 ? "dark" : "light"} ${selectedSquare === square ? "selected" : ""}`}
                        key={square}
                        onClick={() => {
                          if (!selectedSquare) {
                            if (piece) setSelectedSquare(square);
                            return;
                          }
                          if (selectedSquare === square) {
                            setSelectedSquare("");
                            return;
                          }
                          void makeChessMove(token, activeRoom.code, selectedSquare, square)
                            .then((match) => {
                              setChessMatch(match);
                              setSelectedSquare("");
                            })
                            .catch((reason) => setError(String(reason)));
                        }}
                        aria-label={square}
                      >
                        {piece ? <img className="chess-piece" src={chessPieceImages[piece]} alt="" /> : null}
                      </button>
                    );
                  }),
                )}
              </div>
            </div>
          )}
          {activeRoom.game_type === "werewolf" && activeRoom.status === "playing" && werewolfMatch && (
            <div className="werewolf-panel">
              <div className="werewolf-meta">
                <span>{werewolfMatch.phase === "night" ? "مرحلة الليل" : "مرحلة النهار"}</span>
                <small>الجولة {werewolfMatch.round}</small>
              </div>
              {werewolfMatch.your_role && (
                <article className="role-card">
                  <img
                    src={`/assets/werewolf/${werewolfMatch.your_role}.svg`}
                    alt={`دور ${werewolfMatch.your_role}`}
                  />
                  <div>
                    <small>دورك السري</small>
                    <strong>{roleNames[werewolfMatch.your_role] || werewolfMatch.your_role}</strong>
                  </div>
                </article>
              )}
              {werewolfMatch.wolf_ids.length > 0 && (
                <p className="wolf-note">أعضاء الذئاب الظاهرون لك فقط: {werewolfMatch.wolf_ids.length}</p>
              )}
              <div className="alive-list">
                {werewolfMatch.alive.map((playerId) => (
                  <span key={playerId}>لاعب {playerId}</span>
                ))}
              </div>
              {werewolfMatch.event_log.length > 0 && (
                <div className="event-log">
                  {werewolfMatch.event_log.slice(-4).map((event, index) => <p key={index}>{event}</p>)}
                </div>
              )}
            </div>
          )}
          {activeRoom.game_type === "billiards" && activeRoom.status === "playing" && billiardsMatch && (
            <div className="billiards-panel">
              <div className="billiards-status">
                <span>{billiardsMatch.status === "finished" ? "انتهت المباراة" : "دور اللاعب الحالي"}</span>
                <small>{billiardsMatch.current_player_id === user?.id ? "دورك" : "انتظر خصمك"}</small>
              </div>
              <div className="billiards-table">
                {billiardsMatch.balls.filter((ball) => !ball.pocketed).map((ball) => (
                  <span
                    key={ball.id}
                    className={ball.id === 0 ? "cue-ball" : ball.id === 8 ? "black-ball" : "object-ball"}
                    style={{
                      left: `${ball.x / 8}%`,
                      top: `${ball.y / 4}%`,
                    }}
                  >
                    {ball.id > 0 ? ball.id : ""}
                  </span>
                ))}
              </div>
              {billiardsMatch.current_player_id === user?.id && billiardsMatch.status === "playing" && (
                <button
                  type="button"
                  className="primary"
                  onClick={() => void strikeBilliards(token, activeRoom.code, 0, 60)
                    .then(setBilliardsMatch)
                    .catch((reason) => setError(String(reason)))}
                >
                  ضربة مباشرة
                </button>
              )}
            </div>
          )}
          {extraMatch && extraMatch.room_code === activeRoom.code && activeRoom.status === "playing" && (
            <div className="extra-panel">
              <div className="chess-meta">
                <span>{extraMatch.status === "finished" ? "انتهت اللعبة" : "لعبة متعددة اللاعبين"}</span>
                <small>{extraMatch.current_player_id === user?.id ? "دورك" : "انتظر خصمك"}</small>
              </div>
              {extraMatch.game_type === "xo" && (
                <div className="xo-board">
                  {(extraMatch.state.board as (string | null)[]).map((cell, index) => (
                    <button type="button" key={index} onClick={() => {
                      if (extraMatch.current_player_id !== user?.id) return;
                      void actExtraGame(token, activeRoom.code, { index, symbol: "X" })
                        .then(setExtraMatch)
                        .catch((reason) => setError(String(reason)));
                    }}>{cell || ""}</button>
                  ))}
                </div>
              )}
              {extraMatch.game_type === "connect4" && (
                <div className="connect-grid">
                  {((extraMatch.state.board as (string | null)[][]).flatMap((row, rowIndex) =>
                    row.map((cell, columnIndex) => (
                      <button type="button" key={`${rowIndex}-${columnIndex}`} onClick={() => {
                        if (extraMatch.current_player_id === user?.id) {
                          void actExtraGame(token, activeRoom.code, { column: columnIndex, symbol: "R" })
                            .then(setExtraMatch)
                            .catch((reason) => setError(String(reason)));
                        }
                      }}>{cell || ""}</button>
                    )),
                  ))}
                </div>
              )}
              {!["xo", "connect4"].includes(extraMatch.game_type) && (
                <div className="extra-action">
                  <pre>{JSON.stringify(extraMatch.state, null, 2)}</pre>
                  {extraMatch.current_player_id === user?.id && (
                    <button type="button" className="primary" onClick={() => {
                      const action = extraMatch.game_type === "trivia"
                        ? { answer: "باريس" }
                        : extraMatch.game_type === "ludo"
                          ? { piece: 0 }
                          : extraMatch.game_type === "memory"
                            ? { index: 0 }
                            : {};
                      void actExtraGame(token, activeRoom.code, action)
                        .then(setExtraMatch)
                        .catch((reason) => setError(String(reason)));
                    }}>تنفيذ الحركة</button>
                  )}
                </div>
              )}
            </div>
          )}
          <div className="members">
            {activeRoom.members.map((member) => (
              <div className="member" key={member.user.id}>
                <div className="avatar small">{member.user.first_name.charAt(0)}</div>
                <strong>{member.user.first_name}</strong>
                <span className={member.ready ? "ready" : ""}>{member.ready ? "جاهز" : "في الانتظار"}</span>
              </div>
            ))}
          </div>
          <p className="count">{memberCount}/{activeRoom.max_players} لاعبين</p>
          {activeRoom.owner_id === user?.id ? (
            <button className="primary" type="button" onClick={() => token && startRoom(token, activeRoom.code).then(setActiveRoom).catch((reason) => setError(String(reason)))}>
              بدء اللعبة
            </button>
          ) : (
            <button className="primary" type="button" onClick={() => token && readyRoom(token, activeRoom.code).then(setActiveRoom).catch((reason) => setError(String(reason)))}>
              أنا جاهز
            </button>
          )}
        </section>
      )}

      {tab === "friends" && (
        <section className="content">
          <h1>الأصدقاء والمحادثات</h1>
          {notifications.length > 0 && (
            <div className="notification-list">
              {notifications.map((item, index) => (
                <div className="notification" key={index}><strong>{item.title}</strong><p>{item.body}</p></div>
              ))}
            </div>
          )}
          <div className="room-list">
            {friends.length === 0 && <p className="empty">لا توجد صداقات مقبولة بعد.</p>}
            {friends.map((friend) => (
              <div className="room-row" key={friend.id}>
                <span className="avatar small">{friend.first_name.charAt(0)}</span>
                <span><strong>{friend.first_name}</strong><small>@{friend.username || "player"}</small></span>
                <b>متصل</b>
              </div>
            ))}
          </div>
        </section>
      )}
      {tab === "profile" && <section className="content"><h1>الملف الشخصي</h1><div className="profile-card"><div className="avatar large">{user?.first_name?.charAt(0)}</div><h2>{user?.first_name}</h2><p>{user?.wins} فوز · {user?.losses} خسارة · {user?.games_played} مباراة</p></div></section>}

      <nav className="bottom-nav" aria-label="القائمة الرئيسية">
        {[
          ["home", "⌂", "الرئيسية"],
          ["games", "▦", "الألعاب"],
          ["room", "◉", "الغرف"],
          ["friends", "♟", "الأصدقاء"],
          ["profile", "●", "حسابي"],
        ].map(([id, icon, label]) => (
          <button key={id} type="button" className={tab === id ? "active" : ""} onClick={() => setTab(id)}>
            <span>{icon}</span><small>{label}</small>
          </button>
        ))}
      </nav>
    </main>
  );
}
