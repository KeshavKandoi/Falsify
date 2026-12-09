import Workspace from "./workspace";

export default async function Page({searchParams}: {searchParams: Promise<{view?: string}>}) {
  const {view} = await searchParams;
  return <Workspace initialView={view}/>;
}
