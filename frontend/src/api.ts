import type { Room, RoomMember, User } from "./types";

const API_URL = (import.meta.env.VITE_API_URL as string | undefined) || "http://localhost:8000";

function authHeaders(token: string): HeadersInit {
  return { "Content-Type": "application/json", Authorization: `Bearer ${token}` };
}

export async function telegramLogin(initData: string): Promise<{ access_token: string; user: User }> {
  const response = await fetch(`${API_URL}/api/auth/telegram`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ init_data: initData }),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function devLogin(): Promise<{ access_token: string; user: User }> {
  const response = await fetch(`${API_URL}/api/auth/dev`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ telegram_id: 10001, first_name: "لاعب تجريبي", username: "demo_player" }),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function listRooms(token: string): Promise<Room[]> {
  const response = await fetch(`${API_URL}/api/rooms`, { headers: authHeaders(token) });
  if (!response.ok) throw new Error("تعذر تحميل الغرف");
  return response.json();
}

export async function listFriends(token: string): Promise<User[]> {
  const response = await fetch(`${API_URL}/api/friends`, { headers: authHeaders(token) });
  if (!response.ok) throw new Error("تعذر تحميل الأصدقاء");
  return response.json();
}

export async function listNotifications(token: string): Promise<{
  id: number; kind: string; title: string; body: string; is_read: boolean;
}[]> {
  const response = await fetch(`${API_URL}/api/notifications`, { headers: authHeaders(token) });
  if (!response.ok) throw new Error("تعذر تحميل الإشعارات");
  return response.json();
}

export async function sendRoomChat(token: string, code: string, text: string): Promise<{ id: number; text: string }> {
  const response = await fetch(`${API_URL}/api/rooms/${code}/chat`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify({ text }),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function createRoom(token: string, gameType: string, name: string): Promise<Room> {
  const response = await fetch(`${API_URL}/api/rooms`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify({ name, game_type: gameType, max_players: 10, is_private: false }),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function joinRoom(token: string, code: string): Promise<Room> {
  const response = await fetch(`${API_URL}/api/rooms/${code}/join`, {
    method: "POST",
    headers: authHeaders(token),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function readyRoom(token: string, code: string): Promise<Room> {
  const response = await fetch(`${API_URL}/api/rooms/${code}/ready?ready=true`, {
    method: "POST",
    headers: authHeaders(token),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function startRoom(token: string, code: string): Promise<Room> {
  const response = await fetch(`${API_URL}/api/rooms/${code}/start`, {
    method: "POST",
    headers: authHeaders(token),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export interface ChessMatch {
  room_code: string;
  white_user_id: number;
  black_user_id: number;
  fen: string;
  pgn: string;
  status: string;
  winner_user_id: number | null;
  legal_moves: string[];
  check: boolean;
  checkmate: boolean;
  stalemate: boolean;
  turn: "white" | "black";
}

export async function getChessMatch(token: string, code: string): Promise<ChessMatch> {
  const response = await fetch(`${API_URL}/api/rooms/${code}/chess`, { headers: authHeaders(token) });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function makeChessMove(token: string, code: string, fromSquare: string,
                                    toSquare: string): Promise<ChessMatch> {
  const promotion = toSquare.endsWith("1") || toSquare.endsWith("8") ? "q" : undefined;
  const response = await fetch(`${API_URL}/api/rooms/${code}/chess/move`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify({
      from_square: fromSquare,
      to_square: toSquare,
      promotion,
    }),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export interface BilliardsBall {
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  pocketed: boolean;
}

export interface BilliardsMatch {
  room_code: string;
  player_one_id: number;
  player_two_id: number;
  current_player_id: number;
  balls: BilliardsBall[];
  status: string;
  winner_user_id: number | null;
}

export async function getBilliardsMatch(token: string, code: string): Promise<BilliardsMatch> {
  const response = await fetch(`${API_URL}/api/rooms/${code}/billiards`, { headers: authHeaders(token) });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function strikeBilliards(token: string, code: string,
                                     angle: number, power: number): Promise<BilliardsMatch> {
  const response = await fetch(`${API_URL}/api/rooms/${code}/billiards/strike`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify({ angle, power }),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export interface ExtraGameMatch {
  room_code: string;
  game_type: string;
  state: Record<string, unknown>;
  current_player_id: number | null;
  status: string;
  winner_user_id: number | null;
}

export interface WerewolfMatch {
  room_code: string;
  phase: "night" | "day";
  round: number;
  alive: number[];
  status: string;
  winner_team: string | null;
  event_log: string[];
  your_role: string | null;
  wolf_ids: number[];
  votes_count: number;
}

export async function getWerewolfMatch(token: string, code: string): Promise<WerewolfMatch> {
  const response = await fetch(`${API_URL}/api/rooms/${code}/werewolf`, { headers: authHeaders(token) });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function getExtraGame(token: string, code: string): Promise<ExtraGameMatch> {
  const response = await fetch(`${API_URL}/api/rooms/${code}/extra`, { headers: authHeaders(token) });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export async function actExtraGame(token: string, code: string,
                                   action: Record<string, unknown>): Promise<ExtraGameMatch> {
  const response = await fetch(`${API_URL}/api/rooms/${code}/extra/action`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify({ action }),
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json();
}

export function wsUrl(code: string, token: string): string {
  const base = API_URL.replace(/^http/, "ws");
  return `${base}/ws/rooms/${code}?token=${encodeURIComponent(token)}`;
}
