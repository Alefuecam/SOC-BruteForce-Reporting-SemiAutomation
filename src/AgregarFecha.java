import org.apache.commons.csv.CSVFormat;
import org.apache.commons.csv.CSVParser;
import org.apache.commons.csv.CSVPrinter;
import org.apache.commons.csv.CSVRecord;

import java.io.BufferedWriter;
import java.io.FileReader;
import java.io.FileWriter;
import java.io.IOException;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;

public class AgregarFecha {
    public static void procesar(String inputFile, String outputFile) {
	// el archivo de entrada viene de la clase MultiProcesoAgregarFecha

        //String inputFile = "input.csv";
       // String outputFile = "output.csv";
        
	//Aquí obtenemos fecha del día cuando se corre el script
        String currentDate = LocalDate.now().format(DateTimeFormatter.ISO_LOCAL_DATE);

	//Especificamos que primer renglon son los nombres de columnas
        CSVFormat format = CSVFormat.DEFAULT.builder()
                .setHeader()
                .setSkipHeaderRecord(false)
                .build();
	//agregamos un tinyint 1- 7 para mappear de lunes a domingo, 
        try (CSVParser parser = new CSVParser(new FileReader(inputFile), format);
             CSVPrinter printer = new CSVPrinter(new BufferedWriter(new FileWriter(outputFile)), CSVFormat.DEFAULT)) {

            System.out.println("Processing " + inputFile);
		//Creamos una lista Sting con los nombrs de columnas y despues agregamos fecha
            List<String> newHeaders = new ArrayList<>(parser.getHeaderNames());
            newHeaders.add("fecha"); 
            printer.printRecord(newHeaders);
		
            //hacemos un for each para a cada renglon agergar la fecha
            for (CSVRecord record : parser) {
                List<String> newRow = new ArrayList<>();
                
                
                record.forEach(newRow::add);
                

                newRow.add(currentDate);
                
                printer.printRecord(newRow);
            }

            System.out.println("CSV updated successfully!");

        } catch (IOException e) {
            e.printStackTrace();
        }

    }
    
	//main para prueba local
    /*public static void main(String[] args) {
	public static void main(String[] args) {
    	procesar("input.csv", "output.csv");

	}
        
    }*/
}
