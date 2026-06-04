export interface TestItem {
  id: number;
  question: string;
  answer: string;
  keywords: string[];
}

export interface ChatMessage {
  id: string;
  sender: "user" | "bot";
  text: string;
  timestamp: string;
  matchScore?: number;
  matchedId?: number;
}
