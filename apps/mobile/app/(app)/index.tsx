import { useState } from "react";
import { useRouter } from "expo-router";
import {
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { ROLE_LABELS } from "@fleetpilot/shared";
import { useAuth } from "@/context/AuthContext";
import { MobileApiError } from "@/services/api";
import { colors, radius, spacing } from "@/theme/tokens";

export default function WorkspaceScreen() {
  const router = useRouter();
  const { user, organizations, activeOrg, setActiveOrgId, createOrganization, signOut } = useAuth();
  const [orgName, setOrgName] = useState("");
  const [orgSlug, setOrgSlug] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  async function handleCreateOrg() {
    setError(null);
    setCreating(true);
    try {
      await createOrganization(orgName.trim(), orgSlug.trim().toLowerCase());
      setOrgName("");
      setOrgSlug("");
    } catch (err) {
      setError(err instanceof MobileApiError ? err.message : "Failed to create organization.");
    } finally {
      setCreating(false);
    }
  }

  async function handleSignOut() {
    await signOut();
    router.replace("/(auth)/login");
  }

  return (
    <SafeAreaView style={styles.safe}>
      <ScrollView contentContainerStyle={styles.container}>
        <View style={styles.header}>
          <View>
            <Text style={styles.brand}>FleetPilot</Text>
            <Text style={styles.userSub}>{user?.full_name} · {user?.email}</Text>
          </View>
          <Pressable style={styles.signOutBtn} onPress={() => void handleSignOut()}>
            <Text style={styles.signOutText}>Sign out</Text>
          </Pressable>
        </View>

        <View style={styles.card}>
          <Text style={styles.sectionTitle}>Your Organizations</Text>
          {organizations.length === 0 ? (
            <Text style={styles.mutedText}>
              You do not belong to any organization yet. Create one below to get started.
            </Text>
          ) : (
            organizations.map((org) => {
              const selected = activeOrg?.id === org.id;
              return (
                <Pressable
                  key={org.id}
                  onPress={() => setActiveOrgId(org.id)}
                  style={[styles.orgRow, selected && styles.orgRowSelected]}
                >
                  <View>
                    <Text style={styles.orgName}>{org.name}</Text>
                    <Text style={styles.orgMeta}>
                      {org.slug} · {ROLE_LABELS[org.role]}
                    </Text>
                  </View>
                  {selected && <Text style={styles.activeTag}>Active</Text>}
                </Pressable>
              );
            })
          )}
        </View>

        <View style={styles.card}>
          <Text style={styles.sectionTitle}>Create Organization</Text>
          {error && (
            <View style={styles.errorBox}>
              <Text style={styles.errorText}>{error}</Text>
            </View>
          )}
          <Text style={styles.label}>Organization name</Text>
          <TextInput
            style={styles.input}
            placeholder="Acme Logistics"
            placeholderTextColor={colors.subtle}
            value={orgName}
            onChangeText={(text) => {
              setOrgName(text);
              setOrgSlug(
                text
                  .toLowerCase()
                  .replace(/[^a-z0-9]+/g, "-")
                  .replace(/^-+|-+$/g, "")
              );
            }}
          />
          <Text style={styles.label}>Slug</Text>
          <TextInput
            style={styles.input}
            autoCapitalize="none"
            placeholder="acme-logistics"
            placeholderTextColor={colors.subtle}
            value={orgSlug}
            onChangeText={setOrgSlug}
          />
          <Pressable
            style={[styles.button, creating && styles.buttonDisabled]}
            disabled={creating}
            onPress={() => void handleCreateOrg()}
          >
            <Text style={styles.buttonText}>
              {creating ? "Creating..." : "Create organization"}
            </Text>
          </Pressable>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  container: { padding: spacing.lg, gap: spacing.md },
  header: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  brand: { fontSize: 20, fontWeight: "700", color: colors.ink },
  userSub: { fontSize: 13, color: colors.muted, marginTop: 2 },
  signOutBtn: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.sm,
    paddingHorizontal: 12,
    paddingVertical: 7,
    backgroundColor: colors.surface,
  },
  signOutText: { fontSize: 13, fontWeight: "600", color: colors.ink },
  card: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.border,
    padding: spacing.md,
  },
  sectionTitle: { fontSize: 16, fontWeight: "700", color: colors.ink, marginBottom: spacing.sm },
  mutedText: { fontSize: 14, color: colors.muted },
  orgRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    padding: 12,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    marginTop: spacing.sm,
  },
  orgRowSelected: { borderColor: colors.primary, backgroundColor: "#eff6ff" },
  orgName: { fontSize: 15, fontWeight: "600", color: colors.ink },
  orgMeta: { fontSize: 12, color: colors.muted, marginTop: 2 },
  activeTag: { fontSize: 12, fontWeight: "700", color: colors.primary },
  errorBox: {
    backgroundColor: colors.dangerBg,
    borderRadius: radius.sm,
    padding: 10,
    marginBottom: spacing.sm,
  },
  errorText: { color: colors.danger, fontSize: 13 },
  label: { fontSize: 13, fontWeight: "600", color: colors.ink, marginTop: spacing.sm, marginBottom: 4 },
  input: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.md,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: colors.ink,
  },
  button: {
    marginTop: spacing.md,
    backgroundColor: colors.primary,
    borderRadius: radius.md,
    paddingVertical: 12,
    alignItems: "center",
  },
  buttonDisabled: { opacity: 0.6 },
  buttonText: { color: "#ffffff", fontSize: 14, fontWeight: "600" },
});
