export interface User {
  id: number;
  telegram_id: number;
  first_name: string;
  username: string | null;
  photo_url: string | null;
  coins: number;
  xp: number;
  level: number;
  games_played: number;
  wins: number;
  losses: number;
}

export interface RoomMember {
  user: User;
  ready: boolean;
}

export interface Room {
  id: number;
  code: string;
  name: string;
  game_type: string;
  max_players: number;
  is_private: boolean;
  status: string;
  owner_id: number;
  members: RoomMember[];
}
