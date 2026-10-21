import java.io.IOException;
import java.nio.file.*;
import java.time.*;
import java.time.format.TextStyle;
import java.util.Locale;

public class ordenarCarpetas {

    // Files to move - exact names
    private static final String[] TARGET_FILES = {
        "ID-4625-(Intento de Inicio de Sesión Fallido).csv",
        "ID-4740-(Bloqueo de Cuenta).csv",
        "ID-4776-(Validación de Credenciales NTLM).csv",
        "id-4625-localidad.csv",
        "id-4740-localidad.csv",
        "id-4776-localidad.csv",
        "inventario_completo.csv"
    };

    public static void main(String[] args) {

        // --- Calculate previous week's Monday and Sunday ---
        LocalDate today = LocalDate.now();
        // If run on Monday, go back 7 days to get last Monday
        LocalDate lastMonday = today.with(DayOfWeek.MONDAY).minusWeeks(1);
        LocalDate lastSunday = lastMonday.plusDays(6);

        // Build folder name: e.g. "June-01-07"
        String monthName = lastMonday.getMonth()
                .getDisplayName(TextStyle.FULL, Locale.ENGLISH);
        String folderName = String.format("%s-%02d-%02d",
                monthName,
                lastMonday.getDayOfMonth(),
                lastSunday.getDayOfMonth());

        // --- Resolve paths ---
        // src/ is where this .java lives, parent is CodigosJava/
        Path srcDir     = Paths.get(System.getProperty("user.dir"));
        Path codigosDir = srcDir.getParent();  // CodigosJava/
        Path targetDir  = codigosDir.resolve(folderName);

        System.out.println("Run date   : " + today);
        System.out.println("Week range : " + lastMonday + " to " + lastSunday);
        System.out.println("Target dir : " + targetDir);

        // --- Create folder if it doesn't exist ---
        try {
            Files.createDirectories(targetDir);
            System.out.println("Folder ready: " + folderName);
        } catch (IOException e) {
            System.err.println("ERROR: Could not create folder: " + e.getMessage());
            System.exit(1);
        }

        // --- Move files ---
        int moved  = 0;
        int missed = 0;

        for (String fileName : TARGET_FILES) {
            Path source      = codigosDir.resolve(fileName);
            Path destination = targetDir.resolve(fileName);

            if (Files.exists(source)) {
                try {
                    Files.move(source, destination, StandardCopyOption.REPLACE_EXISTING);
                    System.out.println("  [OK] Moved : " + fileName);
                    moved++;
                } catch (IOException e) {
                    System.err.println("  [ERROR] Could not move " + fileName + ": " + e.getMessage());
                }
            } else {
                System.out.println("  [SKIP] Not found: " + fileName);
                missed++;
            }
        }

        // --- Summary ---
        System.out.println("\nDone. Moved: " + moved + " | Not found: " + missed);
    }
}