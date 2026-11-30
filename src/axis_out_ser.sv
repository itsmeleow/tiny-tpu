/* 
 * AXI4-Stream output serializer
 *
 */

module axis_out_ser #(
    parameter DATA_WIDTH = 8,
    parameter ACC_WIDTH = 32
) (
    input  logic        clk,
    input  logic        rst_n,

    // From controller + VPU/downcast
    input  logic        ser_load,
    input  logic        ser_en,
    input  logic        ser_last,
    input  logic        out_fmt, // 0 = FP32 (4B), 1 = FP8 (1B)
    input  logic [ACC_WIDTH-1:0] fp32_in,
    input  logic [DATA_WIDTH-1:0] fp8_in,
    output logic        ser_done,

    // AXI-Stream Master (TPU -> Host)
    output logic [DATA_WIDTH-1:0] m_axis_tdata,
    output logic        m_axis_tvalid,
    input  logic        m_axis_tready,
    output logic        m_axis_tlast
);

    localparam BEATS = (ACC_WIDTH + DATA_WIDTH - 1) / DATA_WIDTH;
    localparam COUNT_WIDTH = BEATS > 1 ? $clog2(BEATS) : 1;
    localparam int LAST_INDEX = BEATS - 1;
    logic [ACC_WIDTH-1:0] shift_reg;
    logic [COUNT_WIDTH-1:0] bytes_left;

    assign m_axis_tvalid = ser_en;
    assign m_axis_tdata  = shift_reg[DATA_WIDTH-1:0];
    assign m_axis_tlast  = ser_en && ser_last && (bytes_left == 0);
    assign ser_done      = ser_en && m_axis_tready && (bytes_left == 0);

    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            shift_reg  <= {ACC_WIDTH{1'b0}};
            bytes_left <= {COUNT_WIDTH{1'b0}};
        end else if (ser_load) begin
            shift_reg  <= out_fmt ? {{(ACC_WIDTH-DATA_WIDTH){1'b0}}, fp8_in} : fp32_in;
            bytes_left <= out_fmt ? {COUNT_WIDTH{1'b0}} : LAST_INDEX[COUNT_WIDTH-1:0];
        end else if (ser_en && m_axis_tready && (bytes_left != 0)) begin
            shift_reg  <= shift_reg >> DATA_WIDTH;
            bytes_left <= bytes_left - 1'b1;
        end
    end

endmodule
