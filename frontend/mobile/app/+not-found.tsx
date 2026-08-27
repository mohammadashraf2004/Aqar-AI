import { Link, Stack } from "expo-router";

import { Heading, Muted, Screen } from "../src/components/ui";

export default function NotFound() {
  return (
    <>
      <Stack.Screen options={{ title: "Not found" }} />
      <Screen>
        <Heading>This screen doesn&apos;t exist.</Heading>
        <Link href="/" className="mt-4">
          <Muted>Go to home</Muted>
        </Link>
      </Screen>
    </>
  );
}
