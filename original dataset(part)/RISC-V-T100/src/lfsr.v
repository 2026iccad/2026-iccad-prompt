module lfsr_counter(	output [19:0]lfsr,
	input wire clk,
	input wire rst
);
	reg [19:0]lfsr_stream;
	wire d0;
	assign lfsr = lfsr_stream;
	assign d0 = lfsr_stream[15]^lfsr_stream[11]^lfsr_stream[7]^lfsr_stream[1];
	always @(posedge clk or negedge rst)
		if(rst==0) begin
			lfsr_stream <= 20'b10011001100110011001;
		end
		else begin
			lfsr_stream <={d0,lfsr_stream[19:1]};
		end
endmodule
