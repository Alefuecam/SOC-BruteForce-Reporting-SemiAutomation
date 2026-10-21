import org.apache.commons.csv.CSVFormat;
import org.apache.commons.csv.CSVParser;
import org.apache.commons.csv.CSVPrinter;
import org.apache.commons.csv.CSVRecord;
import java.io.BufferedWriter;
import java.io.File;
import java.io.FileReader;
import java.io.FileWriter;
import java.io.IOException;
import java.time.LocalDate;
import java.time.DayOfWeek;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;

/*
 * Agrega columna fecha (dia anterior) y diaSemana (int 1=Lunes 7=Domingo).
 * El outputFile puede ser una ruta completa incluyendo subcarpetas,
 * las cuales se crean automaticamente si no existen.
 */
public class AgregarFechaDiaSemana {

    public static void procesar(String inputFile, String outputFile) {
        //System.out.println("HELOOOOOOOOO");
        // ── Fecha y dia de ayer ───────────────────────────────────────────────
        LocalDate today = LocalDate.now();
        String currentDate = today.minusDays(1)
                                  .format(DateTimeFormatter.ISO_LOCAL_DATE);

        int diaSemana = today.getDayOfWeek().getValue(); // Mon=1 Sun=7
        // ajuste: el archivo es de ayer
        if (diaSemana == 1) {
            diaSemana = 7;
        } else {
            diaSemana--;
        }

        // ── Crear carpeta destino si no existe ────────────────────────────────
        File outputFileObj = new File(outputFile);
        File parentDir = outputFileObj.getParentFile();
        //System.out.println("ParentDir de:" + outputFile +" es " + parentDir.getAbsolutePath());
        if (parentDir != null && !parentDir.exists()) {
            parentDir.mkdirs();
            System.out.println("Carpeta creadaa: " + parentDir.getAbsolutePath());
        }

        // ── Formato CSV con headers ───────────────────────────────────────────
        CSVFormat format = CSVFormat.DEFAULT.builder()
                .setHeader()
                .setSkipHeaderRecord(false)
                .build();

        try (
            CSVParser parser = new CSVParser(new FileReader(inputFile), format);
            CSVPrinter printer = new CSVPrinter(
                new BufferedWriter(new FileWriter(outputFileObj)), CSVFormat.DEFAULT)
        ) {
            System.out.println("Processing " + inputFile);
            System.out.println("Output     " + outputFileObj.getAbsolutePath());

            // Headers
            List<String> newHeaders = new ArrayList<>(parser.getHeaderNames());
            newHeaders.add("fecha");
            newHeaders.add("diaSemana");
            printer.printRecord(newHeaders);

            // Rows
            for (CSVRecord record : parser) {
                List<String> newRow = new ArrayList<>();
                record.forEach(newRow::add);
                newRow.add(currentDate);
                newRow.add(String.valueOf(diaSemana));
                printer.printRecord(newRow);
            }

            System.out.println("CSV updated successfully! -> " + outputFile);
            //Ahora guardamos los archivos de inicio en la carpeta del dia anterior para dejar espacio
            //libre para los archivos del dia siguiente
            /*System.out.println("Limpieza");
            System.out.println("Parentdir: " + parentDir.getAbsolutePath());
            File inputFileObj = new File(inputFile);
            System.out.println("input     " + inputFileObj.getAbsolutePath());
            inputFileObj.renameTo(new File(parentDir, inputFileObj.getName()));*/

        } catch (IOException e) {
            e.printStackTrace();
        }
        //afyera porqu ecroq ue tiene el archivo abierto y por eso no s epuede mover
        System.out.println("Limpieza");
        File inputFileObj = new File(inputFile);
        File destination  = new File(parentDir, inputFileObj.getName());
        boolean moved = inputFileObj.renameTo(destination);
        System.out.println("Input moved: " + moved + " -> " + destination.getAbsolutePath());
    }
}