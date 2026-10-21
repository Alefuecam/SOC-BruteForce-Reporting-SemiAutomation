import java.io.*;
import java.sql.*;
import java.time.*;
import java.util.*;
import org.apache.commons.csv.*;

public class AgregarBD {

	static final String URL = "*";
    static final String USER     = "*";
    static final String PASSWORD = "*";

    static final Map<String, Integer> ARCHIVOS = new LinkedHashMap<>();
    static {
        ARCHIVOS.put("id-4625-localidad.csv", 4625);
        ARCHIVOS.put("id-4740-localidad.csv", 4740);
        ARCHIVOS.put("id-4776-localidad.csv", 4776);
    }

    static final int BATCH_SIZE = 1000;

    static final String INSERT_SQL =
        "INSERT INTO FuerzaBrutaEventosDiarios (" +
        "  eventID, ipOrigen, nombreCuenta, estacionTrabajo, hostnameDestino," +
        "  estatus, dominio, connectionIP, osVersion, lastSeen," +
        "  type, sensorVersion, domain, proceso, hostGroup," +
        "  localidad, diaSemana, fecha, totalEventos" +
        ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)";

    public static void main(String[] args) throws Exception {
	//System.out.println("Intentando conexion...");
        //Connection conn = DriverManager.getConnection(URL, USER, PASSWORD);
        //System.out.println("Conexion exitosa!");
        //conn.close();

        System.out.println("=".repeat(52));
        System.out.println(" AgregarBD.java -- Insercion a FuerzaBrutaEventosDiarios");
        System.out.println("=".repeat(52));

        System.out.println("\nIntentando conexion...");
        try (Connection conn = DriverManager.getConnection(URL, USER, PASSWORD)) {
            System.out.println("Conexion exitosa!");
            conn.setAutoCommit(false);

            for (Map.Entry<String, Integer> entry : ARCHIVOS.entrySet()) {
                String archivo = entry.getKey();
                int    eventID = entry.getValue();

                File f = new File(archivo);
                if (!f.exists()) {
                    System.out.println("\n[OMITIDO] No encontrado: " + archivo);
                    continue;
                }

                System.out.println("\n" + "-".repeat(52));
                System.out.println("Procesando: " + archivo + "  (eventID=" + eventID + ")");
                insertarArchivo(conn, archivo, eventID);
            }

            System.out.println("\n" + "=".repeat(52));
            System.out.println(" Proceso completado.");
            System.out.println("=".repeat(52));
        }
    }

    static void insertarArchivo(Connection conn, String archivo, int eventID) throws Exception {

        CSVFormat format = CSVFormat.DEFAULT.builder()
                .setHeader()
                .setSkipHeaderRecord(true)
                .build();

        int totalFilas = 0;
        int totalLote  = 0;

        try (
            CSVParser parser = new CSVParser(
                new BufferedReader(new FileReader(archivo, java.nio.charset.StandardCharsets.UTF_8)), format);//Para evitar problemas de charset especificamos
                //new BufferedReader(new FileReader(archivo)), format);
            PreparedStatement ps = conn.prepareStatement(INSERT_SQL)
        ) {
            for (CSVRecord record : parser) {

                // ipOrigen: 4625 has "IP Origen", 4740/4776 have "Local IP"
                String ipOrigen = getCol(record, "IP Origen");
                if (ipOrigen == null) ipOrigen = getCol(record, "Local IP");

                ps.setInt   (1,  eventID);
                ps.setString(2,  ipOrigen);
                ps.setString(3,  getCol(record, "Nombre de cuenta"));
                ps.setString(4,  getCol(record, "Estacion de trabajo"));
                ps.setString(5,  getCol(record, "Hostname Destino"));
                ps.setString(6,  getCol(record, "Estatus"));
                ps.setString(7,  getCol(record, "Dominio"));
                ps.setString(8,  getCol(record, "Connection IP"));
                ps.setString(9,  getCol(record, "OS Version"));
                ps.setString(10, getCol(record, "Last Seen"));
                ps.setString(11, getCol(record, "Type"));
                ps.setString(12, getCol(record, "Sensor Version"));
                ps.setString(13, getCol(record, "Domain"));
                ps.setString(14, getCol(record, "Proceso"));
                ps.setString(15, getCol(record, "Host Group"));
                ps.setString(16, getCol(record, "Localidad"));
                setTinyInt  (ps, 17, getCol(record, "diaSemana"));
                ps.setString(18, getCol(record, "fecha"));
                setBigInt   (ps, 19, getCol(record, "Total de Eventos"));

                ps.addBatch();
                totalFilas++;
                totalLote++;

                if (totalLote == BATCH_SIZE) {
                    ps.executeBatch();
                    conn.commit();
                    System.out.println("  Lote insertado: " + totalFilas + " filas acumuladas");
                    totalLote = 0;
                }
            }

            if (totalLote > 0) {
                ps.executeBatch();
                conn.commit();
            }
        }

        System.out.println("  Total insertado: " + totalFilas + " filas  (" + archivo + ")");
    }

    // ── Helpers ───────────────────────────────────────────────────────────────

    /** Returns null for empty, '-', 'NULL', or missing columns */
    static String getCol(CSVRecord record, String col) {
        try {
            String val = record.get(col);
            if (val == null || val.isBlank() || val.equals("-") || val.equalsIgnoreCase("NULL")) {
                return null;
            }
            return val.trim();
        } catch (IllegalArgumentException e) {
            return null;
        }
    }

    static void setTinyInt(PreparedStatement ps, int idx, String val) throws SQLException {
        if (val == null) { ps.setNull(idx, Types.TINYINT); return; }
        try { ps.setInt(idx, Integer.parseInt(val.trim())); }
        catch (NumberFormatException e) { ps.setNull(idx, Types.TINYINT); }
    }

    static void setBigInt(PreparedStatement ps, int idx, String val) throws SQLException {
        if (val == null) { ps.setNull(idx, Types.BIGINT); return; }
        try { ps.setLong(idx, Long.parseLong(val.trim())); }
        catch (NumberFormatException e) { ps.setNull(idx, Types.BIGINT); }
    }
}

