import java.io.File;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.format.TextStyle;
import java.util.Locale;

class CsvTask implements Runnable {

    private final String inputFile;
    private final String outputFile;

    public CsvTask(String inputFile, String outputFile) {
        this.inputFile = inputFile;
        this.outputFile = outputFile;
    }

    @Override
    public void run() {
        AgregarFechaDiaSemana.procesar(inputFile, outputFile);
    }
}

public class MultiProcesoAgregarFechaDiaSemana {

    public static void main(String[] args) throws InterruptedException {
	
        // ── Usar AYER (los CSV se descargan y corren al día siguiente) ────────
        LocalDate ayer   = LocalDate.now().minusDays(1);
        LocalDate lunes  = ayer.with(DayOfWeek.MONDAY);
        LocalDate domingo = lunes.plusDays(6);
 
        // Formato carpeta semana: June-02-08
        String mesNombre = lunes.getMonth()
                                .getDisplayName(TextStyle.FULL, Locale.ENGLISH);
        mesNombre = mesNombre.substring(0, 1).toUpperCase()
                  + mesNombre.substring(1).toLowerCase();
 
        String carpetaSemana = String.format("%s-%02d-%02d",
                mesNombre, lunes.getDayOfMonth(), domingo.getDayOfMonth());
 
        // ── Día de ayer en español ────────────────────────────────────────────
        String[] diasEs = {"", "lunes", "martes", "miercoles",
                           "jueves", "viernes", "sabado", "domingo"};
        String diaNombre = diasEs[ayer.getDayOfWeek().getValue()];
 
        // ── Ruta de salida: June-02-08/martes/ ───────────────────
        String outputDir = carpetaSemana   + File.separator
                         + diaNombre;
 
        File dir = new File(outputDir);
        if (!dir.exists()) {
            dir.mkdirs();
            System.out.println("Carpeta creada: " + outputDir);
        }
 
        // ── Inputs viven en CodigosJava/ ──────────────────────────────────────
        //String inputDir = "CodigosJava" + File.separator;
        String out4625 = outputDir + File.separator + "ID-4625-(Intento de Inicio de Sesión Fallido).csv";
        String out4776 = outputDir + File.separator + "ID-4776-(Validación de Credenciales NTLM).csv";
        String out4740 = outputDir + File.separator + "ID-4740-(Bloqueo de Cuenta).csv";
	/*String out4625 = outputDir + File.separator + "ID-4625-test.csv";
	String out4776 = outputDir + File.separator + "ID-4776-test.csv";
	String out4740 = outputDir + File.separator + "ID-4740-test.csv";*/
	System.out.println("outputDir = " + new File(outputDir).getAbsolutePath());
System.out.println("out4625   = " + new File(out4625).getAbsolutePath());
	
        Thread t1 = new Thread(
                //new CsvTask("id-4625-(intento-de-inicio-de-sesion-fallido)-diario.csv", "ID-4625-(Intento de Inicio de Sesión Fallido).csv"));
                new CsvTask("id-4625-(intento-de-inicio-de-sesion-fallido)-diario.csv", out4625));

        Thread t2 = new Thread(
                //new CsvTask("ID4776.csv", "ID-4776-(Validación de Credenciales NTLM).csv"));
                new CsvTask("id-4776-(validacion-de-credenciales-ntlm)-diario.csv", out4776));

        Thread t3 = new Thread(
                //new CsvTask("ID4740.csv", "ID-4740-(Bloqueo de Cuenta).csv"));
                new CsvTask("id-4740-(bloqueo-de-cuenta)-diario.csv", out4740));

        t1.start();
        t2.start();
        t3.start();

        // optional: wait until all finish
        t1.join();
        t2.join();
        t3.join();

        System.out.println("Se procesaron todos los CSV.");
    }
}