import Constants from "expo-constants";

export const ENV = {
  API_URL:
    process.env.EXPO_PUBLIC_API_URL ||
    (Constants.expoConfig?.extra?.apiUrl as string | undefined) ||
    "http://10.0.2.2:8000",
} as const;
