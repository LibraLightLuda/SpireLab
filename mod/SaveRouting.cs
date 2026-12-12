using HarmonyLib;
using MegaCrit.Sts2.Core.Modding;
using MegaCrit.Sts2.Core.Saves;

namespace Sts2Headless;

internal static class SaveRouting
{
    // The game assigns the path flag *after* ModManager.Initialize returns.
    // Select once at the first migration, before Steam sync and profile loading.
    private static bool selected;
    private static bool installed;

    internal static void Install()
    {
        if (installed) return;
        var harmony = new Harmony("SpireLab.SaveRouting");
        harmony.Patch(AccessTools.Method(typeof(AccountScopeUserDataMigrator),
            nameof(AccountScopeUserDataMigrator.MigrateToUserScopedDirectories)),
            prefix: new HarmonyMethod(typeof(SaveRouting), nameof(SelectStorage)));
        harmony.Patch(AccessTools.Method(typeof(ModManager),
            nameof(ModManager.CopyUnmoddedSaveFilesIfNeeded)),
            prefix: new HarmonyMethod(typeof(SaveRouting), nameof(AllowInitialCopy)));
        installed = true;
    }

    private static bool OnlySpireLab()
    {
        if (!installed || ModManager.State != ModManagerState.Initialized) return false;
        bool found = false;
        foreach (var mod in ModManager.Mods)
        {
            if (mod.state is ModLoadState.Disabled or ModLoadState.DisabledDuplicate) continue;
            if (found || mod.state != ModLoadState.Loaded || mod.manifest?.id != "SpireLab"
                || !mod.assemblies.Contains(typeof(SaveRouting).Assembly)) return false;
            found = true;
        }
        return found;
    }

    // Skip the game's one-time copy only for the sole observer.
    private static bool AllowInitialCopy() => !OnlySpireLab();

    private static void SelectStorage()
    {
        if (selected) return;
        selected = true;
        if (OnlySpireLab()) UserDataPathProvider.IsRunningModded = false;
    }

    internal static string Storage => !selected ? "pending" :
        UserDataPathProvider.IsRunningModded ? "modded" : "normal";
}
